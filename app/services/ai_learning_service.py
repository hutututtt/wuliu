from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AILearningCandidate
from app.services.message_classifier import ClassificationResult

LEARNED_PATTERNS_PATH = Path("data/learned_patterns.json")


class AILearningService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def match(self, text: str | None) -> ClassificationResult | None:
        normalized = _normalize_text(text)
        if not normalized:
            return None
        patterns = _load_patterns()
        for item in patterns:
            pattern = str(item.get("pattern") or "")
            if not pattern:
                continue
            match = re.fullmatch(pattern, normalized)
            if not match:
                continue
            classification = str(item.get("classification") or "").strip()
            parsed_template = dict(item.get("parsed_result") or {})
            parsed = {
                key: _render_value(value, match)
                for key, value in parsed_template.items()
                if _render_value(value, match) not in (None, "")
            }
            if classification and parsed:
                return ClassificationResult(
                    classification,
                    parsed,
                    meta={"parse_source": "learned_pattern", "pattern_name": item.get("name")},
                )
        return None

    def learn_from_ai_result(
        self,
        *,
        message_id: int | None,
        customer_id: int | None,
        text: str,
        classification: str,
        parsed_result: dict[str, Any],
        source: str,
    ) -> None:
        normalized = _normalize_text(text)
        if not normalized or classification not in {"driver", "update"}:
            return
        candidate = self._build_candidate(normalized, classification, parsed_result)
        if not candidate:
            return
        self._save_candidate(message_id, customer_id, normalized, classification, candidate, source)
        self._merge_pattern(candidate)

    def _build_candidate(
        self, normalized: str, classification: str, parsed_result: dict[str, Any]
    ) -> dict[str, Any] | None:
        to_city = str(parsed_result.get("to_city") or "").strip()
        from_city = str(parsed_result.get("from_city") or "").strip()
        if classification == "driver" and from_city:
            match = re.fullmatch(r"(?P<city>[\u4e00-\u9fa5]{2,8})这边有车", normalized)
            if match:
                return {
                    "name": "city_has_driver",
                    "pattern": r"(?P<city>[\u4e00-\u9fa5]{2,8})这边有车",
                    "classification": "driver",
                    "parsed_result": {"from_city": "{city}"},
                }
        if classification == "update" and to_city:
            match = re.fullmatch(r"还是(?:去|到)(?P<city>[\u4e00-\u9fa5]{2,8})", normalized)
            if match:
                return {
                    "name": "still_go_city",
                    "pattern": r"还是(?:去|到)(?P<city>[\u4e00-\u9fa5]{2,8})",
                    "classification": "update",
                    "parsed_result": {"to_city": "{city}"},
                }
            match = re.fullmatch(r"改到(?P<city>[\u4e00-\u9fa5]{2,8})(?:了)?", normalized)
            if match:
                return {
                    "name": "change_to_city",
                    "pattern": r"改到(?P<city>[\u4e00-\u9fa5]{2,8})(?:了)?",
                    "classification": "update",
                    "parsed_result": {"to_city": "{city}"},
                }
        return None

    def _save_candidate(
        self,
        message_id: int | None,
        customer_id: int | None,
        normalized: str,
        classification: str,
        candidate: dict[str, Any],
        source: str,
    ) -> None:
        exists = self.db.scalar(
            select(AILearningCandidate).where(
                AILearningCandidate.normalized_text == normalized,
                AILearningCandidate.candidate_type == candidate["name"],
                AILearningCandidate.classification == classification,
            )
        )
        if exists:
            return
        self.db.add(
            AILearningCandidate(
                message_id=message_id,
                customer_id=customer_id,
                source=source,
                candidate_type=candidate["name"],
                text=normalized,
                normalized_text=normalized,
                classification=classification,
                payload=candidate,
                status="applied",
            )
        )
        self.db.flush()

    def _merge_pattern(self, candidate: dict[str, Any]) -> None:
        patterns = _load_patterns()
        for item in patterns:
            if item.get("name") == candidate.get("name"):
                return
        patterns.append(candidate)
        LEARNED_PATTERNS_PATH.parent.mkdir(parents=True, exist_ok=True)
        LEARNED_PATTERNS_PATH.write_text(
            json.dumps(patterns, ensure_ascii=False, indent=2), encoding="utf-8"
        )


def _normalize_text(text: str | None) -> str:
    return "".join(str(text or "").split())


def _load_patterns() -> list[dict[str, Any]]:
    if not LEARNED_PATTERNS_PATH.exists():
        return []
    try:
        payload = json.loads(LEARNED_PATTERNS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return payload if isinstance(payload, list) else []


def _render_value(value: Any, match: re.Match[str]) -> Any:
    if not isinstance(value, str):
        return value
    result = value
    for key, matched in match.groupdict().items():
        result = result.replace(f"{{{key}}}", matched or "")
    return result.strip()
