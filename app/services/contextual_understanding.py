import json
import logging
import math
import re
import hashlib
import time
from pathlib import Path
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.redis import redis_client
from app.models import BusinessSession
from app.services.ai_learning_service import AILearningService
from app.services.local_message_filter import load_or_train_hybrid_filter, load_or_train_model
from app.services.message_classifier import (
    CITY_WORDS_PATH,
    GOODS_WORDS_PATH,
    SITE_WORDS_PATH,
    TRUCK_WORDS_PATH,
    ClassificationResult,
    MessageClassifier,
    load_city_words,
    load_goods_words,
    load_site_words,
    load_truck_words,
)
from app.services.session_completion import session_completion

logger = logging.getLogger(__name__)

NUMERIC_PARSED_FIELDS = {"weight_ton", "volume_cbm", "capacity_ton"}
CHINESE_DIGITS = {
    "零": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}
CHINESE_UNITS = {"十": 10, "百": 100, "千": 1000, "万": 10000}

REFERENCE_WORDS = (
    "上次",
    "之前",
    "老路线",
    "原路线",
    "老地方",
    "原地方",
    "原地址",
    "原装货地",
    "原来的",
    "不变",
    "还是那个",
    "还是那",
    "顺路车",
    "顺路",
    "回程车",
    "回程",
)
STABLE_CARGO_FIELDS = {
    "from_city",
    "to_city",
    "goods_name",
    "weight_ton",
    "volume_cbm",
    "truck_type",
    "truck_length",
    "from_address",
    "to_address",
    "date",
    "relative_day",
}
STABLE_DRIVER_FIELDS = {
    "from_city",
    "to_city",
    "from_address",
    "to_address",
    "truck_type",
    "truck_length",
    "weight_ton",
    "plate_number",
    "phone",
    "date",
    "relative_day",
}
KNOWN_SITE_CITY_MAP = {
    "龙钢": "铜川",
    "龙钢门口": "铜川",
}


class ContextualUnderstandingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.classifier = MessageClassifier()
        self.learning = AILearningService(db)

    def understand(self, customer_id: int | None, text: str | None) -> ClassificationResult:
        if learned := self.learning.match(text):
            return learned
        base = self.classifier.classify(text)
        if not customer_id or base.classification == "ignore":
            return _with_meta(base, parse_source="rule")
        self._last_ai_error = None
        if referenced := self._resolve_reference(customer_id, text or "", base):
            return referenced
        if contextual_update := self._enrich_update_from_latest_session(
            customer_id,
            text or "",
            base,
        ):
            return contextual_update
        ai_reasons = self._ai_enrichment_reasons(base)
        ai_attempted = False
        if ai_reasons:
            ai_attempted = True
            if ai_result := self._understand_with_ai(customer_id, text or "", base):
                return ai_result
        if self._is_clear_rule_result(base) and not ai_reasons:
            _learn_dictionary_words(base.classification, base.parsed_result or {})
            return _with_meta(base, parse_source="rule")
        if not ai_attempted:
            if ai_result := self._understand_with_ai(customer_id, text or "", base):
                return ai_result
        _learn_dictionary_words(base.classification, base.parsed_result or {})
        pending_reasons = self._pending_ai_enrichment_reasons(base.parsed_result or {})
        if pending_reasons:
            pending_meta: dict[str, Any] = {
                "parse_source": "rule_ai_pending",
                "ai_enrichment_needed": True,
                "ai_enrichment_reasons": pending_reasons,
            }
            if ai_error := getattr(self, "_last_ai_error", None):
                pending_meta.update(ai_error)
            return _with_meta(base, **pending_meta)
        return _with_meta(base, parse_source="rule")

    @staticmethod
    def _is_clear_rule_result(result: ClassificationResult) -> bool:
        if result.classification in {"cargo", "driver"} and result.parsed_result:
            return True
        return result.classification in {
            "update",
            "confirm",
            "reject",
            "complete",
            "cancel",
        } and bool(result.parsed_result)

    def _resolve_reference(
        self,
        customer_id: int,
        text: str,
        base: ClassificationResult,
    ) -> ClassificationResult | None:
        normalized = "".join(str(text or "").split())
        if not any(word in normalized for word in REFERENCE_WORDS):
            return None
        session_type = self._reference_session_type(normalized)
        session = self._latest_session(customer_id, session_type)
        if not session or not session.state:
            return None
        session_type = session.session_type
        fields = STABLE_DRIVER_FIELDS if session_type == "driver" else STABLE_CARGO_FIELDS
        previous_state = dict(session.state or {})
        base_parsed = dict(base.parsed_result or {})
        parsed = {key: value for key, value in previous_state.items() if key in fields}
        parsed.update(base.parsed_result or {})
        MessageClassifier._drop_location_references(parsed)
        _drop_stale_referenced_addresses(parsed, previous_state, base_parsed)
        parsed["context_reference"] = "previous_session"
        can_update_session = session.status not in {"closed", "cancelled", "completed"}
        classification = (
            "update"
            if can_update_session
            and (
                base.classification == "update"
                or MessageClassifier._looks_like_update_intent(normalized)
            )
            else session_type
        )
        return ClassificationResult(
            classification,
            parsed,
            _rule_context_meta(parsed),
        )

    def _enrich_update_from_latest_session(
        self,
        customer_id: int,
        text: str,
        base: ClassificationResult,
    ) -> ClassificationResult | None:
        if base.classification != "update" or not base.parsed_result:
            return None
        base_parsed = dict(base.parsed_result or {})
        if not self._should_enrich_update_context(base_parsed):
            return None
        session = self._session_for_context_update(customer_id, base_parsed)
        if not session or not session.state:
            return None
        if session.status in {"closed", "cancelled", "completed"}:
            return None
        fields = STABLE_DRIVER_FIELDS if session.session_type == "driver" else STABLE_CARGO_FIELDS
        previous_state = dict(session.state or {})
        parsed = {key: value for key, value in previous_state.items() if key in fields}
        parsed.update(base_parsed)
        MessageClassifier._drop_location_references(parsed)
        _drop_stale_referenced_addresses(parsed, previous_state, base_parsed)
        parsed["context_reference"] = "previous_session"
        return ClassificationResult("update", parsed, _rule_context_meta(parsed))

    def _session_for_context_update(
        self,
        customer_id: int,
        parsed: dict[str, Any],
    ) -> BusinessSession | None:
        batch_item_index = parsed.get("_batch_item_index")
        if batch_item_index:
            sessions = self.db.scalars(
                select(BusinessSession)
                .where(
                    BusinessSession.customer_id == customer_id,
                    BusinessSession.status.in_(["collecting", "ready"]),
                )
                .order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
            ).all()
            for session in sessions:
                state = session.state or {}
                if str(state.get("_batch_item_index") or "") == str(batch_item_index):
                    return session
        return self._latest_session(customer_id)

    @staticmethod
    def _should_enrich_update_context(parsed: dict[str, Any]) -> bool:
        keys = {key for key, value in parsed.items() if value not in (None, "", [], {})}
        if not keys:
            return False
        return bool(
            keys
            & {
                "from_city",
                "to_city",
                "from_address",
                "to_address",
                "goods_name",
                "weight_ton",
                "volume_cbm",
                "truck_type",
                "truck_length",
                "date",
                "relative_day",
                "capacity_ton",
                "phone",
                "plate_number",
            }
        )

    @staticmethod
    def _reference_session_type(text: str) -> str | None:
        cargo_hints = ("货", "装车", "货源")
        driver_hints = ("车", "司机", "空车", "车源", "顺路", "回程")
        if any(hint in text for hint in driver_hints) and not any(
            hint in text for hint in cargo_hints
        ):
            return "driver"
        if any(hint in text for hint in cargo_hints):
            return "cargo"
        return None

    def _latest_session(
        self, customer_id: int, session_type: str | None = None
    ) -> BusinessSession | None:
        stmt = select(BusinessSession).where(BusinessSession.customer_id == customer_id)
        if session_type:
            stmt = stmt.where(BusinessSession.session_type == session_type)
        return self.db.scalar(
            stmt.order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
        )

    def _understand_with_ai(
        self,
        customer_id: int,
        text: str,
        base: ClassificationResult,
    ) -> ClassificationResult | None:
        if not settings.ai_api_key or settings.ai_provider.lower() in {"", "mock", "none"}:
            return None
        sessions = self._recent_sessions(customer_id)
        if not sessions and base.classification not in {"cargo", "driver", "update"}:
            return None
        if base.classification not in {"cargo", "driver"}:
            filter_result = self._local_filter_business_message(text)
            if filter_result is False:
                return ClassificationResult(
                    "chat",
                    {
                        "local_filter": "not_business",
                        "confidence": getattr(self, "_last_filter_confidence", None),
                    },
                    {"parse_source": "local_filter_drop"},
                )
        try:
            payload = self._call_ai(text, base, sessions)
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            self._last_ai_error = _ai_error_meta(exc)
            logger.warning("AI understanding skipped: %s", exc)
            return None
        classification = str(payload.get("classification") or "").strip()
        parsed = payload.get("parsed_result")
        if classification not in {
            "cargo",
            "driver",
            "update",
            "confirm",
            "reject",
            "complete",
            "cancel",
            "chat",
            "ignore",
            "mixed",
        }:
            return None
        if not isinstance(parsed, dict):
            parsed = {}
        parsed = _sanitize_parsed_result(parsed)
        if base.classification in {"cargo", "driver"} and classification in {
            base.classification,
            "update",
            "chat",
            "ignore",
        }:
            classification = base.classification
        if (
            classification == "driver"
            and _should_keep_cargo_intent(text, base, parsed)
        ):
            classification = "cargo"
        if (
            classification == "cargo"
            and _should_keep_driver_intent(text, base, parsed)
        ):
            classification = "driver"
        if classification in {"cargo", "driver", "update"}:
            parsed = _merge_ai_with_rule_result(base.parsed_result or {}, parsed)
            parsed = _restore_explicit_datetime_from_text(text, parsed)
            parsed = _correct_ai_route_direction(text, parsed)
            parsed = _move_multi_site_city_to_address(parsed)
            parsed = _normalize_ai_merged_addresses(parsed)
            parsed = _normalize_specific_site_city_fields(parsed)
            parsed = _normalize_placeholder_city_fields(parsed)
            parsed = _normalize_compact_truck_fields(parsed)
        parse_source = "deepseek_cache" if getattr(self, "_last_ai_cache_hit", False) else "deepseek_live"
        _learn_dictionary_words(classification, parsed)
        return ClassificationResult(classification, parsed, {"parse_source": parse_source})

    def _local_filter_business_message(self, text: str) -> bool | None:
        if not settings.local_filter_enabled:
            return None
        try:
            if settings.local_filter_strategy == "hybrid":
                model = load_or_train_hybrid_filter(
                    Path(settings.local_filter_model_path),
                    fasttext_model_path=Path(settings.local_filter_fasttext_model_path),
                    fasttext_confidence=settings.local_filter_fasttext_confidence,
                )
            else:
                model = load_or_train_model(Path(settings.local_filter_model_path))
            prediction = model.predict(text)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Local message filter skipped: %s", exc)
            return None
        self._last_filter_confidence = prediction.confidence
        return (
            prediction.is_business
            and prediction.confidence >= settings.local_filter_min_confidence
        )

    def _recent_sessions(self, customer_id: int) -> list[dict[str, Any]]:
        rows = self.db.scalars(
            select(BusinessSession)
            .where(BusinessSession.customer_id == customer_id)
            .order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
            .limit(5)
        ).all()
        return [
            {
                "session_type": item.session_type,
                "status": item.status,
                "state": item.state or {},
            }
            for item in rows
        ]

    @staticmethod
    def _needs_ai_enrichment(result: ClassificationResult) -> bool:
        return bool(ContextualUnderstandingService._ai_enrichment_reasons(result))

    @staticmethod
    def _ai_enrichment_reasons(result: ClassificationResult) -> list[str]:
        if result.classification == "update":
            return list(
                dict.fromkeys(
                    [
                        *_location_ai_enrichment_reasons(result.parsed_result or {}),
                        *_capacity_ai_enrichment_reasons(result.parsed_result or {}),
                    ]
                )
            )
        if result.classification not in {"cargo", "driver"}:
            return []
        parsed = result.parsed_result or {}
        reasons = ContextualUnderstandingService._location_ai_enrichment_reasons(parsed)
        reasons.extend(_capacity_ai_enrichment_reasons(parsed))
        completion = session_completion(result.classification, parsed)
        if completion["is_complete"]:
            return list(dict.fromkeys(reasons))
        required_missing = set(completion.get("missing_fields") or [])
        if result.classification == "driver":
            missing = required_missing & {"去向", "车长", "车型", "可装时间"}
        else:
            missing = required_missing & {"卸货地", "货物名称", "重量/体积", "装货时间"}
        reasons.extend(f"missing:{field}" for field in sorted(missing))
        return list(dict.fromkeys(reasons))

    @staticmethod
    def _location_ai_enrichment_reasons(parsed: dict[str, Any]) -> list[str]:
        return _location_ai_enrichment_reasons(parsed)

    @staticmethod
    def _pending_ai_enrichment_reasons(parsed: dict[str, Any]) -> list[str]:
        return list(
            dict.fromkeys(
                [
                    *_location_ai_enrichment_reasons(parsed),
                    *_capacity_ai_enrichment_reasons(parsed),
                ]
            )
        )

    def _call_ai(
        self,
        text: str,
        base: ClassificationResult,
        sessions: list[dict[str, Any]],
    ) -> dict[str, Any]:
        cache_key = _ai_cache_key(text, base, sessions)
        if cached := _read_ai_cache(cache_key):
            self._last_ai_cache_hit = True
            return cached
        self._last_ai_cache_hit = False
        if self.db.in_transaction() and not (self.db.new or self.db.dirty or self.db.deleted):
            self.db.rollback()
        request_json = {
            "model": settings.ai_model or _default_ai_model(),
            "temperature": 0,
            "max_tokens": settings.ai_max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "你是物流业务消息解析器，只返回JSON。"
                        "classification只能是cargo、driver、update、confirm、reject、"
                        "complete、cancel、chat、ignore。"
                        "parsed_result只保留from_city、to_city、goods_name、weight_ton、"
                        "from_address、to_address、volume_cbm、truck_type、truck_length、date、relative_day、"
                        "capacity_ton、phone、plate_number、reason、confirmed、rejected、completed、cancelled。"
                        "rule_result只是本地粗解析，必须重新阅读message原文并补齐缺失字段，"
                        "不要只复述rule_result。车在/现在在后面的城市填from_city，"
                        "遇到县区、厂区、钢厂、园区、镇村、简称或错别字地点时，"
                        "厂名、园区名、钢厂名、物流园名、村镇名、简称优先填to_address/from_address，"
                        "如果原文只有厂名、园区名、钢厂名、简称等线索，请结合常识推测其所属城市，"
                        "把最可能的行政区写进to_city；"
                        "如果原文是“建龙或黄义”这类多个可能厂名或地点候选，不要把整段当城市，"
                        "候选厂名/地点串必须写到address，to_city写最可能的城市猜测，"
                        "不要把包含“或/、/多候选”的串原样写进to_city。"
                        "货车车型词如箱货/厢车/高栏/平板填truck_type。"
                        "如果用户说全国可去/to_city可填全国；随时发车可填relative_day=随时。"
                        "不要直接生成数据库状态，只判断用户意图和结构化字段。"
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "message": text,
                            "rule_result": {
                                "classification": base.classification,
                                "parsed_result": base.parsed_result,
                            },
                            "recent_sessions": sessions,
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        }
        response = None
        last_exc: httpx.HTTPError | None = None
        for attempt in range(3):
            try:
                response = httpx.post(
                    f"{_ai_base_url()}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.ai_api_key}"},
                    json=request_json,
                    timeout=12,
                    trust_env=False,
                )
                break
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt == 2:
                    raise
                time.sleep(0.5 * (attempt + 1))
        if response is None and last_exc:
            raise last_exc
        logger.info(
            "AI understanding request: %s",
            json.dumps(
                {
                    "model": settings.ai_model or _default_ai_model(),
                    "message": text,
                    "rule_result": {
                        "classification": base.classification,
                        "parsed_result": base.parsed_result,
                    },
                    "recent_sessions": sessions,
                },
                ensure_ascii=False,
            ),
        )
        response.raise_for_status()
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        logger.info("AI understanding raw response: %s", content)
        result = json.loads(_strip_json_fence(content))
        _write_ai_cache(cache_key, result)
        return result


def _with_meta(result: ClassificationResult, **meta: Any) -> ClassificationResult:
    merged = dict(result.meta or {})
    merged.update(meta)
    return ClassificationResult(result.classification, result.parsed_result, merged)


def _rule_context_meta(parsed: dict[str, Any]) -> dict[str, Any]:
    meta: dict[str, Any] = {"parse_source": "rule_context"}
    reasons = ContextualUnderstandingService._pending_ai_enrichment_reasons(parsed)
    if reasons:
        meta.update(
            {
                "ai_enrichment_needed": True,
                "ai_enrichment_reasons": reasons,
            }
        )
    return meta


def _ai_base_url() -> str:
    provider = settings.ai_provider.lower()
    if provider == "deepseek":
        return "https://api.deepseek.com"
    return "https://api.openai.com/v1"


def _default_ai_model() -> str:
    return "deepseek-chat" if settings.ai_provider.lower() == "deepseek" else "gpt-4o-mini"


def _ai_error_meta(exc: Exception) -> dict[str, Any]:
    provider = settings.ai_provider.lower() or "unknown"
    meta: dict[str, Any] = {
        "ai_enrichment_attempted": True,
        "ai_provider": provider,
        "ai_error_type": exc.__class__.__name__,
    }
    if isinstance(exc, httpx.HTTPStatusError):
        status_code = exc.response.status_code
        meta["ai_error_status"] = status_code
        meta["ai_error_code"] = f"{provider}_http_{status_code}"
    elif isinstance(exc, httpx.HTTPError):
        meta["ai_error_code"] = f"{provider}_http_error"
    else:
        meta["ai_error_code"] = f"{provider}_parse_error"
    return meta


def _ai_cache_key(
    text: str,
    base: ClassificationResult,
    sessions: list[dict[str, Any]],
) -> str:
    payload = {
        "provider": settings.ai_provider.lower(),
        "model": settings.ai_model or _default_ai_model(),
        "message": _normalize_cache_text(text),
        "rule_result": {
            "classification": base.classification,
            "parsed_result": _stable_payload(base.parsed_result or {}),
        },
        "recent_sessions": _stable_payload(sessions),
        "schema_version": 2,
    }
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()
    return f"ai-understanding:{digest}"


def _read_ai_cache(cache_key: str) -> dict[str, Any] | None:
    if not settings.ai_cache_enabled:
        return None
    if cached := _read_ai_cache_from_redis(cache_key):
        return cached
    return _read_ai_cache_from_file(cache_key)


def _write_ai_cache(cache_key: str, payload: dict[str, Any]) -> None:
    if not settings.ai_cache_enabled:
        return
    record = {
        "expires_at": (
            datetime.now(UTC) + timedelta(seconds=max(settings.ai_cache_ttl_seconds, 60))
        ).isoformat(),
        "payload": payload,
    }
    _write_ai_cache_to_redis(cache_key, record)
    _write_ai_cache_to_file(cache_key, record)


def _read_ai_cache_from_redis(cache_key: str) -> dict[str, Any] | None:
    try:
        raw = redis_client.get(cache_key)
    except Exception as exc:
        logger.debug("AI cache Redis read skipped: %s", exc)
        return None
    if not raw:
        return None
    try:
        record = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return _valid_cached_payload(record)


def _write_ai_cache_to_redis(cache_key: str, record: dict[str, Any]) -> None:
    try:
        redis_client.setex(
            cache_key,
            max(settings.ai_cache_ttl_seconds, 60),
            json.dumps(record, ensure_ascii=False),
        )
    except Exception as exc:
        logger.debug("AI cache Redis write skipped: %s", exc)


def _read_ai_cache_from_file(cache_key: str) -> dict[str, Any] | None:
    cache_path = Path(settings.ai_cache_path)
    if not cache_path.exists():
        return None
    try:
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    record = cache.get(cache_key) if isinstance(cache, dict) else None
    return _valid_cached_payload(record)


def _write_ai_cache_to_file(cache_key: str, record: dict[str, Any]) -> None:
    cache_path = Path(settings.ai_cache_path)
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
        except json.JSONDecodeError:
            cache = {}
        if not isinstance(cache, dict):
            cache = {}
        cache[cache_key] = record
        _prune_ai_cache(cache)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as exc:
        logger.debug("AI cache file write skipped: %s", exc)


def _valid_cached_payload(record: Any) -> dict[str, Any] | None:
    if not isinstance(record, dict):
        return None
    expires_at = record.get("expires_at")
    try:
        expires = datetime.fromisoformat(str(expires_at))
    except ValueError:
        return None
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if expires <= datetime.now(UTC):
        return None
    payload = record.get("payload")
    return payload if isinstance(payload, dict) else None


def _prune_ai_cache(cache: dict[str, Any], *, max_items: int = 20000) -> None:
    now = datetime.now(UTC)
    for key, record in list(cache.items()):
        expires_at = record.get("expires_at") if isinstance(record, dict) else None
        try:
            expires = datetime.fromisoformat(str(expires_at))
        except ValueError:
            cache.pop(key, None)
            continue
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if expires <= now:
            cache.pop(key, None)
    if len(cache) <= max_items:
        return
    ordered = sorted(
        cache.items(),
        key=lambda item: str(item[1].get("expires_at") if isinstance(item[1], dict) else ""),
    )
    for key, _ in ordered[: len(cache) - max_items]:
        cache.pop(key, None)


def _normalize_cache_text(text: str) -> str:
    return re.sub(r"\s+", "", str(text or "").strip().lower())


def _stable_payload(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _stable_payload(value[key])
            for key in sorted(value)
            if value[key] not in (None, "", [], {})
        }
    if isinstance(value, list):
        return [_stable_payload(item) for item in value]
    return value


def _strip_json_fence(value: str) -> str:
    text = value.strip()
    match = re.fullmatch(r"```(?:json)?\s*(?P<body>.*?)\s*```", text, flags=re.S)
    return match.group("body") if match else text


def _sanitize_parsed_result(value: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "from_city",
        "from_address",
        "to_city",
        "to_address",
        "goods_name",
        "weight_ton",
        "volume_cbm",
        "truck_type",
        "truck_length",
        "date",
        "relative_day",
        "capacity_ton",
        "phone",
        "plate_number",
        "reason",
        "confirmed",
        "rejected",
        "completed",
        "cancelled",
        "batch_items",
        "batch_count",
        "batch_message",
    }
    sanitized: dict[str, Any] = {}
    for key, item in value.items():
        if key not in allowed or item in (None, "", [], {}):
            continue
        if key in NUMERIC_PARSED_FIELDS:
            number = _coerce_positive_number(item, field=key)
            if number is not None:
                sanitized[key] = number
            continue
        if key == "batch_items":
            batch_items = _sanitize_batch_items(item)
            if batch_items:
                sanitized[key] = batch_items
            continue
        if key in {"from_address", "to_address"} and isinstance(item, str):
            address = MessageClassifier._clean_address(item)
            if address:
                sanitized[key] = address
            continue
        sanitized[key] = item
    return sanitized


def _sanitize_batch_items(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    sanitized_items: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        sanitized: dict[str, Any] = {}
        classification = str(item.get("classification") or "").strip()
        if classification in {
            "cargo",
            "driver",
            "update",
            "confirm",
            "reject",
            "complete",
            "cancel",
            "chat",
            "ignore",
        }:
            sanitized["classification"] = classification
        if isinstance(item.get("parsed_result"), dict):
            parsed_result = _sanitize_parsed_result(item["parsed_result"])
            if parsed_result:
                sanitized["parsed_result"] = parsed_result
        flat_fields = {
            key: field_value
            for key, field_value in item.items()
            if key not in {"classification", "parsed_result", "text"}
        }
        sanitized.update(_sanitize_parsed_result(flat_fields))
        if text := str(item.get("text") or "").strip():
            sanitized["text"] = text
        if any(key in sanitized for key in ("parsed_result", "from_city", "to_city", "goods_name", "plate_number")):
            sanitized_items.append(sanitized)
    return sanitized_items


def _coerce_positive_number(value: Any, *, field: str) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        number = float(value)
    elif isinstance(value, str):
        number = _number_from_text(value, field=field)
        if number is None:
            return None
    else:
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return round(number, 2)


def _number_from_text(value: str, *, field: str) -> float | None:
    text = value.strip()
    if not text:
        return None
    if match := re.search(r"(?P<number>\d+(?:\.\d+)?)\s*(?P<unit>万|千|k|K)?", text):
        number = float(match.group("number"))
        unit = match.group("unit")
        return number
    if match := re.search(r"[零一二两三四五六七八九十百千万]+", text):
        return float(_parse_chinese_number(match.group(0)))
    return None


def _parse_chinese_number(text: str) -> int:
    total = 0
    section = 0
    number = 0
    for char in text:
        if char in CHINESE_DIGITS:
            number = CHINESE_DIGITS[char]
            continue
        unit = CHINESE_UNITS.get(char)
        if unit is None:
            continue
        if unit == 10000:
            section = (section + number) * unit
            total += section
            section = 0
        else:
            section += (number or 1) * unit
        number = 0
    return total + section + number


def _normalize_ai_merged_addresses(parsed: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(parsed)
    for address_key, city_key in (
        ("from_address", "from_city"),
        ("to_address", "to_city"),
    ):
        address = normalized.get(address_key)
        city = normalized.get(city_key)
        if not isinstance(address, str) or not isinstance(city, str):
            continue
        clean_address = MessageClassifier._clean_address(address)
        if (
            clean_address != city
            and clean_address.startswith(city)
            and not _looks_like_multi_site(clean_address)
            and not _has_specific_location_tail(clean_address, city)
        ):
            clean_address = city
        if clean_address:
            normalized[address_key] = clean_address
    return normalized


def _normalize_specific_site_city_fields(parsed: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(parsed)
    for city_key, address_key in (("from_city", "from_address"), ("to_city", "to_address")):
        city = str(normalized.get(city_key) or "").strip()
        address = str(normalized.get(address_key) or "").strip()
        address_mapped_city = _known_site_city(address)
        if address_mapped_city:
            normalized[city_key] = address_mapped_city
            normalized[address_key] = MessageClassifier._clean_address(address)
            continue
        if not city:
            continue
        mapped_city = _known_site_city(city)
        if mapped_city:
            normalized[city_key] = mapped_city
            if not address or _same_location_text(address, city) or address == mapped_city:
                normalized[address_key] = MessageClassifier._clean_address(address or city)
            continue
        base_city = _coarse_city_from_specific_location(city)
        if not base_city or base_city == city:
            continue
        address = str(normalized.get(address_key) or "").strip()
        normalized[city_key] = base_city
        if not address or _same_location_text(address, city) or address == base_city:
            normalized[address_key] = MessageClassifier._clean_address(address or city)
    return normalized


def _known_site_city(value: str | None) -> str | None:
    text = MessageClassifier._clean_address(str(value or ""))
    if not text:
        return None
    for site, city in sorted(KNOWN_SITE_CITY_MAP.items(), key=lambda item: len(item[0]), reverse=True):
        if text == site or text.startswith(site):
            return city
    return None


def _normalize_placeholder_city_fields(parsed: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(parsed)
    for city_key, address_key in (("from_city", "from_address"), ("to_city", "to_address")):
        city = str(normalized.get(city_key) or "").strip()
        if not city or not _looks_like_placeholder_city(city):
            continue
        address = str(normalized.get(address_key) or "").strip()
        if not address:
            site_name = city.replace("所在城市", "")
            if site_name and site_name != city:
                normalized[address_key] = MessageClassifier._clean_address(site_name)
            normalized.pop(city_key, None)
            continue
        inferred = _city_from_pickup_hint(address, fallback="")
        if inferred and inferred != city and not _looks_like_placeholder_city(inferred):
            normalized[city_key] = inferred
        else:
            normalized.pop(city_key, None)
    return normalized


def _looks_like_placeholder_city(value: str | None) -> bool:
    text = str(value or "").strip()
    return bool(text and any(token in text for token in ("所在城市", "未知", "不确定", "无法确定")))


def _coarse_city_from_specific_location(value: str | None) -> str | None:
    text = MessageClassifier._clean_city(str(value or ""))
    if not text:
        return None
    candidates = sorted(load_city_words() | load_site_words(), key=len, reverse=True)
    for candidate in candidates:
        if text != candidate and text.startswith(candidate) and _has_specific_location_tail(
            text, candidate
        ):
            return candidate
    if text in load_city_words() or text in load_site_words():
        return text
    return None


def _normalize_compact_truck_fields(parsed: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(parsed)
    truck_type = str(normalized.get("truck_type") or "").strip()
    if truck_type:
        split = MessageClassifier._split_compact_truck_word(truck_type)
        if split:
            truck_length, clean_type = split
            normalized["truck_length"] = normalized.get("truck_length") or truck_length
            normalized["truck_type"] = clean_type
    truck_length = _normalize_truck_length_value(normalized.get("truck_length"))
    if truck_length:
        normalized["truck_length"] = truck_length
    return normalized


def _normalize_truck_length_value(value: Any) -> str | None:
    if value in (None, "") or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    alias = MessageClassifier._normalize_compact_truck_length(text)
    if alias:
        return alias
    if re.fullmatch(r"\d{1,2}(?:\.\d{1,2})?", text):
        return f"{text}米"
    if match := MessageClassifier.truck_length_pattern.search(text):
        return MessageClassifier._format_truck_length(match)
    return text


def _correct_ai_route_direction(text: str, parsed: dict[str, Any]) -> dict[str, Any]:
    if not parsed:
        return parsed
    pickup_hint = _extract_pickup_hint(text)
    driver_origin_hint = _extract_driver_origin_hint(text)
    destination_hint = _extract_destination_hint(text)
    if not pickup_hint and not driver_origin_hint and not destination_hint:
        return parsed
    corrected = dict(parsed)
    origin_hint = driver_origin_hint or pickup_hint
    from_city = str(corrected.get("from_city") or "").strip()
    to_city = str(corrected.get("to_city") or "").strip()
    if destination_hint and _same_location_text(from_city, destination_hint):
        corrected["to_city"] = destination_hint
        fallback_city = _city_from_pickup_hint(origin_hint, fallback=to_city)
        if fallback_city and not _same_location_text(fallback_city, destination_hint):
            _set_optional_city(
                corrected,
                "from_city",
                fallback_city,
            )
            if origin_hint:
                corrected["from_address"] = MessageClassifier._clean_address(origin_hint)
            corrected.pop("to_address", None)
        elif origin_hint:
            corrected.pop("from_city", None)
            corrected.pop("from_address", None)
            corrected.pop("to_address", None)
    elif destination_hint and to_city and _looks_like_multi_site(to_city):
        corrected["to_city"] = destination_hint
        corrected["from_address"] = MessageClassifier._clean_address(
            origin_hint or corrected.get("from_address") or to_city
        )
        if origin_hint:
            _set_optional_city(
                corrected,
                "from_city",
                _city_from_pickup_hint(origin_hint, fallback=from_city),
            )
        corrected.pop("to_address", None)

    if origin_hint:
        pickup_address = MessageClassifier._clean_address(origin_hint)
        hinted_city = _city_from_pickup_hint(origin_hint, fallback="")
        if pickup_address and _looks_like_multi_site(pickup_address):
            corrected["from_address"] = pickup_address
        if hinted_city and not _same_location_text(hinted_city, str(corrected.get("to_city") or "")):
            corrected["from_city"] = hinted_city
            if pickup_address and pickup_address != hinted_city:
                corrected["from_address"] = pickup_address
            elif corrected.get("from_address") and not _same_location_text(
                str(corrected.get("from_address") or ""),
                hinted_city,
            ):
                corrected.pop("from_address", None)
        if pickup_address and _same_location_text(str(corrected.get("to_city") or ""), pickup_address):
            corrected["from_address"] = pickup_address
            _set_optional_city(
                corrected,
                "from_city",
                _city_from_pickup_hint(
                    origin_hint,
                    fallback=str(corrected.get("from_city") or ""),
                ),
            )
            if destination_hint:
                corrected["to_city"] = destination_hint
            corrected.pop("to_address", None)
        elif pickup_address and not corrected.get("from_address"):
            corrected["from_address"] = pickup_address
            if not corrected.get("from_city"):
                _set_optional_city(
                    corrected,
                    "from_city",
                    _city_from_pickup_hint(origin_hint, fallback=""),
                )
    return _move_multi_site_city_to_address(corrected)


def _set_optional_city(parsed: dict[str, Any], key: str, value: str | None) -> None:
    city = str(value or "").strip()
    if city:
        parsed[key] = city
    else:
        parsed.pop(key, None)


def _move_multi_site_city_to_address(parsed: dict[str, Any]) -> dict[str, Any]:
    corrected = dict(parsed)
    for city_key, address_key in (("from_city", "from_address"), ("to_city", "to_address")):
        city = str(corrected.get(city_key) or "").strip()
        if not _looks_like_multi_site(city):
            continue
        corrected[address_key] = corrected.get(address_key) or MessageClassifier._clean_address(city)
        corrected.pop(city_key, None)
    return corrected


def _extract_pickup_hint(text: str) -> str | None:
    patterns = (
        r"(?:货在|装货在|货源在|厂里在|装货地[:：]?|装货点[:：]?)(?P<value>[^，,。；;\n]+)",
        r"(?P<value>[\u4e00-\u9fa5A-Za-z0-9/、或]{2,24}(?:厂门口|厂区|园区|钢厂|货场|物流园|冷库|那个院|场子|附近))",
    )
    for pattern in patterns:
        match = re.search(pattern, text or "")
        if not match:
            continue
        prefix = (text or "")[max(0, match.start() - 2) : match.start()]
        if any(prefix.endswith(token) for token in ("想去", "可去", "能跑", "可跑", "找")):
            continue
        value = MessageClassifier._clean_address(match.group("value"))
        if value and value not in {"想", "可", "能", "找"}:
            return value
    return None


def _extract_driver_origin_hint(text: str) -> str | None:
    patterns = (
        r"(?:刚卸完在|卸完在|刚卸好在|车在|空着在|空车在|现在在|人在)(?P<value>[^，,。；;\n]+)",
        r"(?P<value>[\u4e00-\u9fa5]{2,8})这边有车",
    )
    for pattern in patterns:
        match = re.search(pattern, text or "")
        if not match:
            continue
        raw_value = re.sub(
            r"^(?:刚卸完在|卸完在|刚卸好在|车在|空着在|空车在|现在在|人在)+",
            "",
            match.group("value"),
        )
        value = MessageClassifier._clean_address(raw_value)
        if not value or value in {"有车", "空车", "找货", "这边"}:
            continue
        return value
    return None


def _extract_destination_hint(text: str) -> str | None:
    patterns = (
        r"(?:先奔|奔|送到|卸到|发往|去|到|目的地[:：]?|卸货地[:：]?)(?P<value>[\u4e00-\u9fa5]{2,12})",
        r"(?:想去|可去|能跑|可跑|找)(?P<value>[\u4e00-\u9fa5]{2,12})",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, text or ""):
            start = max(0, match.start() - 4)
            if any(token in (text or "")[start : match.start()] for token in ("不", "别", "不要", "先别")):
                continue
            city = MessageClassifier._clean_explicit_destination(match.group("value"))
            if city:
                return city
    return None


def _same_location_text(left: str | None, right: str | None) -> bool:
    left_text = MessageClassifier._clean_address(str(left or ""))
    right_text = MessageClassifier._clean_address(str(right or ""))
    if not left_text or not right_text:
        return False
    return left_text == right_text or left_text in right_text or right_text in left_text


def _location_conflicts(existing: Any, incoming: Any) -> bool:
    if existing in (None, "") or incoming in (None, ""):
        return False
    return not _same_location_text(str(existing), str(incoming))


def _drop_stale_referenced_addresses(
    parsed: dict[str, Any],
    previous_state: dict[str, Any],
    base_parsed: dict[str, Any],
) -> None:
    for city_key, address_key in (("from_city", "from_address"), ("to_city", "to_address")):
        incoming_city = base_parsed.get(city_key)
        previous_city = previous_state.get(city_key)
        if not _location_conflicts(previous_city, incoming_city):
            continue
        if address_key not in parsed:
            continue
        incoming_address = base_parsed.get(address_key)
        previous_address = previous_state.get(address_key)
        if incoming_address not in (None, "") and not _same_location_text(
            str(incoming_address),
            str(previous_address or ""),
        ):
            continue
        parsed.pop(address_key, None)


def _looks_like_multi_site(value: str | None) -> bool:
    text = str(value or "")
    return bool(text and any(token in text for token in ("或", "/", "、")))


def _has_specific_location_tail(address: str, city: str) -> bool:
    if not address or not city or not address.startswith(city) or address == city:
        return False
    tail = address[len(city) :]
    return bool(
        tail
        and re.search(
            r"(?:东|西|南|北|边|门口|场子|院|厂|园区|经开区|开发区|新区|冷库|货场|物流园|附近|高速口|路口|收费站)",
            tail,
        )
    )


def _city_from_pickup_hint(value: str | None, *, fallback: str) -> str:
    text = str(value or "").strip()
    if text:
        city = MessageClassifier._city_from_address(text)
        if city and not _looks_like_multi_site(city):
            return city
    return "" if _looks_like_multi_site(fallback) else fallback


def _should_keep_cargo_intent(
    text: str,
    base: ClassificationResult,
    ai_parsed: dict[str, Any],
) -> bool:
    normalized = str(text or "")
    merged = {**(base.parsed_result or {}), **(ai_parsed or {})}
    has_cargo_payload = bool(
        merged.get("goods_name")
        or merged.get("weight_ton")
        or merged.get("volume_cbm")
    )
    if not has_cargo_payload:
        return False
    strong_cargo_hints = (
        "有一票",
        "一票",
        "货在",
        "厂里",
        "需要车",
        "叫车",
        "找车",
        "发货",
        "装货",
        "装车",
        "拉货",
        "有货",
    )
    has_strong_cargo_hint = any(hint in normalized for hint in strong_cargo_hints)
    strong_driver_hints = (
        "有车",
        "空车",
        "空着",
        "车在",
        "找货",
        "刚卸完",
        "刚卸好",
        "卸完在",
        "师傅说",
        "司机说",
    )
    has_strong_driver_hint = any(hint in normalized for hint in strong_driver_hints)
    if base.classification == "cargo":
        return True
    if has_strong_driver_hint:
        return False
    if has_strong_cargo_hint:
        return True
    if MessageClassifier._has_driver_availability_hint(normalized) and not has_strong_cargo_hint:
        return False
    if merged.get("plate_number"):
        return False
    cargo_text_hints = (
        "厂里",
        "货",
        "货源",
        "发货",
        "装货",
        "装车",
        "需要车",
        "叫车",
        "找车",
        "有货",
    )
    if any(hint in normalized for hint in cargo_text_hints):
        return True
    return bool(
        (merged.get("from_city") or merged.get("from_address"))
        and (merged.get("to_city") or merged.get("to_address"))
    )


def _should_keep_driver_intent(
    text: str,
    base: ClassificationResult,
    ai_parsed: dict[str, Any],
) -> bool:
    if base.classification != "driver":
        return False
    normalized = str(text or "")
    merged = {**(base.parsed_result or {}), **(ai_parsed or {})}
    strong_driver_hints = (
        "有车",
        "空车",
        "空着",
        "车在",
        "找货",
        "刚卸完",
        "刚卸好",
        "卸完在",
        "师傅说",
        "司机说",
    )
    if not any(hint in normalized for hint in strong_driver_hints):
        return False
    if any(hint in normalized for hint in ("有一票", "货在", "需要车", "叫车", "发货", "装货")):
        return False
    return bool(
        merged.get("plate_number")
        or merged.get("truck_type")
        or merged.get("truck_length")
        or merged.get("weight_ton")
    )


def _merge_ai_with_rule_result(
    rule_parsed: dict[str, Any],
    ai_parsed: dict[str, Any],
) -> dict[str, Any]:
    merged = dict(rule_parsed)
    merged.update(ai_parsed)
    if not str(ai_parsed.get("to_city") or "").strip():
        raw_rule_to_city = str(rule_parsed.get("to_city") or "").strip()
        if raw_rule_to_city and any(token in raw_rule_to_city for token in ("或", "/", "、")):
            merged.pop("to_city", None)
    if not str(ai_parsed.get("from_city") or "").strip():
        raw_rule_from_city = str(rule_parsed.get("from_city") or "").strip()
        if raw_rule_from_city and any(token in raw_rule_from_city for token in ("或", "/", "、")):
            merged.pop("from_city", None)
    return merged


def _restore_explicit_datetime_from_text(text: str, parsed: dict[str, Any]) -> dict[str, Any]:
    explicit = _explicit_datetime_from_text(text)
    if explicit is None:
        return parsed
    current = _parsed_datetime(parsed.get("date"))
    if current is not None and (current.hour, current.minute) != (0, 0):
        return parsed
    restored = dict(parsed)
    restored["date"] = explicit.isoformat(timespec="minutes")
    return restored


def _explicit_datetime_from_text(text: str) -> datetime | None:
    match = re.search(
        r"(?P<year>20\d{2})年(?P<month>\d{1,2})月(?P<day>\d{1,2})日?"
        r"[^0-9]{0,6}(?P<period>上午|早上|中午|下午|晚上|凌晨)?"
        r"(?P<hour>\d{1,2})(?:点|时)(?:(?P<minute>\d{1,2})分?)?",
        text or "",
    )
    if not match:
        return None
    hour = int(match.group("hour"))
    period = match.group("period") or ""
    if period in {"下午", "晚上"} and hour < 12:
        hour += 12
    if period == "中午" and hour < 11:
        hour += 12
    try:
        return datetime(
            int(match.group("year")),
            int(match.group("month")),
            int(match.group("day")),
            hour,
            int(match.group("minute") or 0),
        )
    except ValueError:
        return None


def _parsed_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def _has_coarse_or_ambiguous_location(parsed: dict[str, Any]) -> bool:
    return bool(_location_ai_enrichment_reasons(parsed))


def _location_ai_enrichment_reasons(parsed: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    for key in ("from_city", "to_city", "from_address", "to_address"):
        value = parsed.get(key)
        if not isinstance(value, str):
            continue
        text = value.strip()
        if not text:
            continue
        if any(token in text for token in ("或", "/", "、")):
            reasons.append(f"{key}:multi_candidate")
        if key.endswith("_city") and _looks_like_non_dictionary_location(text):
            reasons.append(f"{key}:non_dictionary_location")
        if key.endswith("_city") and _looks_like_site_or_specific_location(text):
            reasons.append(f"{key}:site_or_specific_location")
        if key.endswith("_address") and _looks_like_coarse_address(text):
            reasons.append(f"{key}:coarse_address")
        if key.endswith("_address") and _looks_like_generic_region(text):
            reasons.append(f"{key}:generic_region")
    return list(dict.fromkeys(reasons))


def _capacity_ai_enrichment_reasons(parsed: dict[str, Any]) -> list[str]:
    length = _truck_length_value(parsed.get("truck_length") or parsed.get("truck_length_required"))
    weight = _positive_number(
        parsed.get("weight_ton")
        or parsed.get("capacity_ton")
        or parsed.get("weight")
    )
    if length is None or weight is None:
        return []
    max_weight = _reasonable_weight_for_length(length)
    if max_weight is not None and weight > max_weight:
        return [f"capacity_conflict:length_{length:g}_weight_{weight:g}"]
    return []


def _truck_length_value(value: Any) -> float | None:
    if value in (None, ""):
        return None
    text = str(value).strip()
    chinese_decimal = re.search(r"(?P<major>\d{1,2})\s*米\s*(?P<minor>\d{1,2})(?!\d)", text)
    if chinese_decimal:
        return float(f"{chinese_decimal.group('major')}.{chinese_decimal.group('minor')}")
    normalized = MessageClassifier._normalize_compact_truck_length(text)
    if normalized:
        text = normalized
    match = re.search(r"\d+(?:\.\d+)?", text)
    return float(match.group()) if match else None


def _positive_number(value: Any) -> float | None:
    if isinstance(value, bool) or value in (None, ""):
        return None
    if isinstance(value, int | float):
        number = float(value)
    else:
        match = re.search(r"\d+(?:\.\d+)?", str(value))
        if not match:
            return None
        number = float(match.group())
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def _reasonable_weight_for_length(length: float) -> float | None:
    if length <= 4.3:
        return 8.0
    if length <= 6.9:
        return 15.0
    if length <= 9.7:
        return 25.0
    if length <= 13.8:
        return 38.0
    if length <= 17.6:
        return 60.0
    return None


def _looks_like_site_or_specific_location(value: str) -> bool:
    text = MessageClassifier._clean_city(value)
    if not text:
        return False
    if text in load_site_words():
        return True
    return bool(re.search(r"(?:厂|园区|货场|物流园|基地|公司|冷库|场子|院|码头)$", text))


def _looks_like_coarse_address(value: str) -> bool:
    text = MessageClassifier._clean_address(str(value or ""))
    if not text:
        return False
    return bool(
        any(token in text for token in ("或", "/", "、"))
        or re.search(r"(?:那个|那边|这边|附近|周边|北边|南边|哪个园区|下面县里|厂门口|场子|院)$", text)
    )


def _looks_like_generic_region(value: str) -> bool:
    text = MessageClassifier._clean_address(str(value or ""))
    if not text:
        return False
    if text in {"沪苏杭", "江浙沪", "苏锡常"}:
        return True
    return bool(
        text in {"周边", "附近", "周围", "周边县市"}
        or re.search(r"(?:那片|下面县里|哪个园区|附近园区|周边|附近|周围)(?:方向)?$", text)
    )


def _looks_like_non_dictionary_location(value: str) -> bool:
    if value in {"全国"}:
        return False
    if any(token in value for token in ("附近", "周边", "周围")):
        return False
    if value in load_city_words():
        return False
    normalized = re.sub(r"(?:省|市|县|区|镇|乡)$", "", value)
    if normalized in load_city_words():
        return False
    return bool(re.fullmatch(r"[\u4e00-\u9fa5]{2,8}", value))


def _learn_dictionary_words(classification: str, parsed: dict[str, Any]) -> None:
    if classification not in {"cargo", "driver", "update"} or not parsed:
        return
    for key in ("from_city", "to_city"):
        city = str(parsed.get(key) or "").strip()
        if _should_learn_city_word(city):
            _append_dictionary_word(
                CITY_WORDS_PATH,
                city,
                cache_clear=load_city_words.cache_clear,
                skip_words={"全国"},
            )
    _append_dictionary_word(
        TRUCK_WORDS_PATH,
        str(parsed.get("truck_type") or "").strip(),
        cache_clear=load_truck_words.cache_clear,
    )
    _append_dictionary_word(
        GOODS_WORDS_PATH,
        str(parsed.get("goods_name") or "").strip(),
        cache_clear=load_goods_words.cache_clear,
    )
    for key in ("from_address", "to_address"):
        _append_dictionary_word(
            SITE_WORDS_PATH,
            str(parsed.get(key) or "").strip(),
            cache_clear=load_site_words.cache_clear,
        )


def _should_learn_city_word(value: str) -> bool:
    if not value or value in {"全国"}:
        return False
    if MessageClassifier._is_location_reference(value):
        return False
    if value.endswith(("了", "吧", "啊", "呀", "呢", "哈", "吗")):
        return False
    if any(token in value for token in ("附近", "周边", "周围", "或", "/", "、")):
        return False
    if re.search(r"(?:厂|园区|货场|物流园|基地|公司|工厂)", value):
        return False
    if _coarse_city_from_specific_location(value) not in (None, value):
        return False
    return bool(re.fullmatch(r"[\u4e00-\u9fa5]{2,8}", value))


def _append_dictionary_word(
    path: Path,
    word: str,
    *,
    cache_clear: Any,
    skip_words: set[str] | None = None,
) -> None:
    word = word.strip()
    if not word or word in (skip_words or set()) or len(word) > 20:
        return
    if path == CITY_WORDS_PATH and not _should_learn_city_word(word):
        return
    if path == TRUCK_WORDS_PATH and MessageClassifier._split_compact_truck_word(word):
        return
    if path == SITE_WORDS_PATH and (
        MessageClassifier.plate_pattern.fullmatch(word)
        or MessageClassifier._split_compact_truck_word(word)
        or re.fullmatch(r"\d+(?:\.\d+)?(?:米)?", word)
        or any(token in word for token in ("刚卸", "这边有车", "不是广告", "晚点补", "地址晚点补", "找", "想", "催"))
    ):
        return
    if not re.fullmatch(r"[\u4e00-\u9fa5A-Za-z0-9.]+", word):
        return
    try:
        existing = (
            {
                line.strip()
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            }
            if path.exists()
            else set()
        )
        if word in existing:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        needs_newline = path.exists() and path.stat().st_size > 0 and not path.read_text(
            encoding="utf-8"
        ).endswith("\n")
        with path.open("a", encoding="utf-8") as handle:
            if needs_newline:
                handle.write("\n")
            handle.write(word)
        cache_clear()
    except OSError as exc:
        logger.debug("Dictionary learning skipped for %s: %s", path, exc)
