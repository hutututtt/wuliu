import asyncio
import logging
import uuid
from typing import Any
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.paths import read_json_path_candidates, runtime_data_path
from app.core.redis import redis_client
from app.jobs.celery_app import celery_app
from app.models import Customer, Message
from app.services.business_session_service import BusinessSessionService
from app.services.attachment_transcription import AttachmentTranscriptionService
from app.services.contextual_understanding import ContextualUnderstandingService
from app.services.message_classifier import MessageClassifier
from app.services.wecom_client import WeComClient
from app.services.wecom_kf_event_store import save_latest_kf_event

logger = logging.getLogger(__name__)


class MessageIngestService:
    aggregation_seconds = 10

    def __init__(self, db: Session) -> None:
        self.db = db
        self.classifier = MessageClassifier()
        self.transcriber = AttachmentTranscriptionService()

    def ingest_wecom_event(self, payload: dict[str, Any]) -> None:
        self._save_debug_event(payload)
        event_name = self._get_payload_value(payload, "Event")
        if event_name == "kf_msg_or_event":
            save_latest_kf_event(payload)
            token = self._get_payload_value(payload, "Token")
            open_kfid = self._get_payload_value(payload, "OpenKfId")
            try:
                redis_client.xadd("wecom:kf_events", payload)
            except Exception as exc:
                logger.warning("Redis unavailable while storing WeCom event: %s", exc)
            try:
                celery_app.send_task(
                    "wecom.sync_kf_messages",
                    kwargs={
                        "token": token,
                        "open_kfid": open_kfid,
                    },
                )
            except Exception as exc:
                logger.warning("Celery unavailable while scheduling WeCom sync: %s", exc)
            return

        if event_name or self._get_payload_value(payload, "InfoType"):
            return

        content = payload.get("Content")
        external_msg_id = payload.get("MsgId")
        external_userid = payload.get("FromUserName") or payload.get("ExternalUserID")
        open_kfid = payload.get("OpenKfId")
        self.ingest_message(
            external_userid=external_userid,
            open_kfid=open_kfid,
            external_msg_id=external_msg_id,
            msg_type=payload.get("MsgType", "text"),
            content=content,
            raw_payload=payload,
        )

    @staticmethod
    def _save_debug_event(payload: dict[str, Any]) -> None:
        try:
            import json
            from pathlib import Path

            debug_payload = {
                key: value
                for key, value in payload.items()
                if key.lower()
                in {
                    "tousername",
                    "fromusername",
                    "createtime",
                    "timestamp",
                    "msgtype",
                    "event",
                    "infotype",
                    "token",
                    "openkfid",
                    "open_kfid",
                    "externaluserid",
                    "external_userid",
                    "suiteid",
                }
            }
            latest_callback_path = runtime_data_path("latest_wecom_callback.json")
            latest_callback_path.parent.mkdir(parents=True, exist_ok=True)
            latest_callback_path.write_text(
                json.dumps(debug_payload, ensure_ascii=False, indent=2)
            )
            history_path = runtime_data_path("wecom_callback_history.json")
            history_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                history_path_candidates = read_json_path_candidates("wecom_callback_history.json")
                history = []
                for candidate in history_path_candidates:
                    if candidate.exists():
                        history = json.loads(candidate.read_text())
                        break
            except json.JSONDecodeError:
                history = []
            history.insert(0, debug_payload)
            history_path.write_text(json.dumps(history[:20], ensure_ascii=False, indent=2))
        except Exception as exc:
            logger.warning("Failed to write WeCom callback debug file: %s", exc)

    @staticmethod
    def _get_payload_value(payload: dict[str, Any], key: str) -> Any:
        normalized_key = key.lower().replace("_", "")
        for payload_key, payload_value in payload.items():
            if payload_key.lower().replace("_", "") == normalized_key:
                return payload_value
        return None

    def ingest_kf_message(self, payload: dict[str, Any]) -> Message:
        msg_type = payload.get("msgtype", "text")
        transcription = self.transcriber.transcribe(msg_type=msg_type, payload=payload)
        content = transcription.text if transcription and transcription.text else self._extract_kf_content(payload)
        return self.ingest_message(
            external_userid=payload.get("external_userid"),
            open_kfid=payload.get("open_kfid"),
            external_msg_id=payload.get("msgid"),
            msg_type=msg_type,
            content=content,
            processed_content=self._initial_processed_content(msg_type, content, transcription),
            media_id=self._extract_media_id(payload),
            raw_payload=payload,
        )

    def ingest_audit_message(self, payload: dict[str, Any]) -> Message | None:
        msgid = payload.get("msgid") or payload.get("msg_id")
        if msgid:
            existing = self.db.scalar(select(Message).where(Message.external_msg_id == msgid))
            if existing:
                return existing

        action = payload.get("action") or "send"
        msg_type = payload.get("msgtype", "text")
        roomid = payload.get("roomid") or payload.get("room_id")
        from_userid = payload.get("from") or payload.get("from_userid")
        tolist = payload.get("tolist") or []
        sender_type = self._audit_sender_type(from_userid, payload)
        external_userid = from_userid if sender_type == "customer" else None
        source = "wecom_audit_group" if roomid else "wecom_audit_dm"
        content = self._extract_audit_content(payload)
        media_id = self._extract_audit_media_id(payload)

        customer = self._get_or_create_customer(
            external_userid,
            None,
            source_channel=source,
        )
        if customer is None and sender_type == "staff":
            customer = self._audit_staff_message_customer(roomid, tolist)
        should_parse = (
            action == "send"
            and sender_type == "customer"
            and msg_type in {"text", "voice", "location"}
            and bool(content)
        )
        classification = None
        if should_parse:
            understanding = ContextualUnderstandingService(self.db)
            classification = understanding.understand(customer.id if customer else None, content)

        message = Message(
            customer_id=customer.id if customer else None,
            source=source,
            external_msg_id=msgid,
            audit_seq=self._as_int(payload.get("seq")),
            roomid=roomid,
            from_userid=from_userid,
            tolist=tolist if isinstance(tolist, list) else [str(tolist)],
            action=action,
            sender_type=sender_type,
            msg_type=msg_type,
            content=content,
            processed_content=self._initial_processed_content(msg_type, content),
            media_id=media_id,
            raw_payload=payload,
            classification=classification.classification if classification else None,
            parsed_result=classification.parsed_result if classification else None,
            parsing_meta=classification.meta if classification else {"parse_source": "skipped"},
        )
        self.db.add(message)
        self.db.commit()
        self.db.refresh(message)

        if classification:
            understanding.learning.learn_from_ai_result(
                message_id=message.id,
                customer_id=customer.id if customer else None,
                text=content or "",
                classification=classification.classification,
                parsed_result=classification.parsed_result or {},
                source=str((classification.meta or {}).get("parse_source") or "rule"),
            )
            self.db.commit()
            BusinessSessionService(self.db).apply_message(message)
            if customer and classification.classification != "ignore":
                self._append_to_aggregation_buffer(customer.id, content or "")
        return message

    def sync_kf_messages_inline(
        self, token: str | None, open_kfid: str | None, max_pages: int = 3
    ) -> None:
        asyncio.run(self._sync_kf_messages_inline_async(token, open_kfid, max_pages))

    async def _sync_kf_messages_inline_async(
        self, token: str | None, open_kfid: str | None, max_pages: int
    ) -> None:
        client = WeComClient()
        cursor: str | None = None
        for _ in range(max_pages):
            payload = await client.sync_kf_messages(
                cursor=cursor,
                token=token,
                open_kfid=open_kfid,
                limit=1000,
            )
            for message in payload.get("msg_list") or payload.get("message_list") or []:
                self.ingest_kf_message(message)
            cursor = payload.get("next_cursor")
            if not payload.get("has_more") or not cursor:
                break

    def ingest_message(
        self,
        *,
        external_userid: str | None,
        open_kfid: str | None,
        external_msg_id: str | None,
        msg_type: str,
        content: str | None,
        raw_payload: dict[str, Any],
        media_id: str | None = None,
        processed_content: str | None = None,
    ) -> Message:
        if external_msg_id:
            existing = self.db.scalar(
                select(Message).where(Message.external_msg_id == external_msg_id)
            )
            if existing:
                return existing

        customer = self._get_or_create_customer(external_userid, open_kfid)
        understanding = ContextualUnderstandingService(self.db)
        classification = understanding.understand(customer.id if customer else None, content)
        message = Message(
            customer_id=customer.id if customer else None,
            source="wecom_kf",
            external_msg_id=external_msg_id,
            sender_type="customer",
            msg_type=msg_type,
            content=content,
            processed_content=processed_content
            if processed_content is not None
            else self._initial_processed_content(msg_type, content),
            media_id=media_id,
            raw_payload=raw_payload,
            classification=classification.classification,
            parsed_result=classification.parsed_result,
            parsing_meta=classification.meta or {},
        )
        self.db.add(message)
        self.db.commit()
        self.db.refresh(message)
        understanding.learning.learn_from_ai_result(
            message_id=message.id,
            customer_id=customer.id if customer else None,
            text=content or "",
            classification=classification.classification,
            parsed_result=classification.parsed_result or {},
            source=str((classification.meta or {}).get("parse_source") or "rule"),
        )
        self.db.commit()

        if customer and classification.classification != "ignore":
            BusinessSessionService(self.db).apply_message(message)
            self._append_to_aggregation_buffer(customer.id, content or "")
        return message

    def _get_or_create_customer(
        self,
        external_userid: str | None,
        open_kfid: str | None,
        source_channel: str = "wecom_kf",
    ) -> Customer | None:
        if not external_userid:
            return None
        customer = self.db.scalar(
            select(Customer).where(Customer.wecom_external_userid == external_userid)
        )
        if customer:
            if open_kfid and not customer.wecom_open_kfid:
                customer.wecom_open_kfid = open_kfid
                self.db.commit()
            self.db.refresh(customer)
            return customer

        customer = Customer(
            customer_type="unknown",
            name=external_userid,
            wecom_external_userid=external_userid,
            wecom_open_kfid=open_kfid,
            source_channel=source_channel,
        )
        self.db.add(customer)
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def update_customer_profile(
        self, external_userid: str, profile: dict[str, Any]
    ) -> Customer | None:
        customer = self._get_or_create_customer(external_userid, profile.get("open_kfid"))
        if not customer:
            return None

        nickname = profile.get("nickname") or profile.get("name")
        avatar = profile.get("avatar") or profile.get("avatar_url")
        gender = profile.get("gender")
        unionid = profile.get("unionid")

        if nickname:
            customer.name = nickname
        if avatar:
            customer.avatar_url = avatar
        if gender is not None:
            customer.gender = str(gender)
        if unionid:
            customer.wecom_unionid = unionid
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def _append_to_aggregation_buffer(self, customer_id: int, content: str | None) -> None:
        content = (content or "").strip()
        if not content:
            return
        key = f"aggregation:customer:{customer_id}"
        marker_key = f"{key}:marker"
        marker = uuid.uuid4().hex
        try:
            redis_client.rpush(key, content)
            redis_client.expire(key, self.aggregation_seconds * 3)
            redis_client.setex(marker_key, self.aggregation_seconds * 3, marker)
            celery_app.send_task(
                "messages.aggregate_customer",
                args=[customer_id],
                kwargs={"expected_marker": marker},
                countdown=self.aggregation_seconds,
            )
        except Exception as exc:
            logger.warning(
                "Message aggregation skipped because Redis/Celery is unavailable: %s",
                exc,
            )

    @staticmethod
    def _initial_processed_content(
        msg_type: str, content: str | None, transcription: object | None = None
    ) -> str | None:
        if transcription is not None and getattr(transcription, "text", None):
            return getattr(transcription, "text")
        if not content:
            return None
        if msg_type in {"text", "voice", "location"}:
            return content
        return None

    @staticmethod
    def _extract_kf_content(payload: dict[str, Any]) -> str | None:
        msg_type = payload.get("msgtype")
        if msg_type == "text":
            return payload.get("text", {}).get("content")
        if msg_type == "voice":
            return payload.get("voice", {}).get("recognition")
        if msg_type == "location":
            location = payload.get("location", {})
            return location.get("name") or location.get("address")
        return None

    @staticmethod
    def _audit_sender_type(from_userid: str | None, payload: dict[str, Any]) -> str:
        if payload.get("sender_type") in {"customer", "staff", "system"}:
            return payload["sender_type"]
        if not from_userid:
            return "system"
        if str(from_userid).startswith(("wm", "wo")):
            return "customer"
        if str(from_userid).startswith("sys"):
            return "system"
        return "staff"

    def _audit_staff_message_customer(
        self,
        roomid: str | None,
        tolist: Any,
    ) -> Customer | None:
        recipients = tolist if isinstance(tolist, list) else [tolist]
        external_recipients = [
            str(item)
            for item in recipients
            if item and str(item).startswith(("wm", "wo"))
        ]
        if len(external_recipients) == 1:
            customer = self._get_or_create_customer(
                external_recipients[0],
                None,
                source_channel="wecom_audit_dm",
            )
            if customer is not None:
                return customer
        if not roomid:
            return None
        customer_ids = [
            item
            for item in self.db.scalars(
                select(Message.customer_id)
                .where(
                    Message.roomid == roomid,
                    Message.sender_type == "customer",
                    Message.customer_id.is_not(None),
                )
                .distinct()
            ).all()
            if item is not None
        ]
        if len(customer_ids) != 1:
            return None
        return self.db.get(Customer, customer_ids[0])

    @staticmethod
    def _extract_audit_content(payload: dict[str, Any]) -> str | None:
        msg_type = payload.get("msgtype")
        if msg_type == "text":
            text = payload.get("text") or {}
            return text.get("content") or payload.get("content")
        if msg_type == "voice":
            voice = payload.get("voice") or {}
            return voice.get("recognition") or voice.get("content")
        if msg_type == "location":
            location = payload.get("location") or {}
            return location.get("title") or location.get("address")
        return payload.get("content")

    @staticmethod
    def _extract_audit_media_id(payload: dict[str, Any]) -> str | None:
        msg_type = payload.get("msgtype")
        media_payload = payload.get(msg_type, {}) if msg_type else {}
        return media_payload.get("sdkfileid") or media_payload.get("media_id")

    @staticmethod
    def _as_int(value: Any) -> int | None:
        try:
            return int(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _extract_media_id(payload: dict[str, Any]) -> str | None:
        msg_type = payload.get("msgtype")
        media_payload = payload.get(msg_type, {}) if msg_type else {}
        return media_payload.get("media_id")

    @staticmethod
    def _segment_external_msg_id(msgid: str | None, index: int) -> str | None:
        if not msgid:
            return None
        return f"{msgid}::segment::{index}"

    @staticmethod
    def _split_compound_text(content: str) -> list[str]:
        text = (content or "").strip()
        if not text:
            return []
        inline_segments = MessageIngestService._split_inline_routes(text)
        if len(inline_segments) > 1:
            return inline_segments
        lines = [line.strip() for line in re.split(r"[\r\n]+", text) if line.strip()]
        if len(lines) <= 1:
            return [text]

        route_like = 0
        for line in lines:
            if re.search(r"[\u4e00-\u9fa5]{2,8}\s*(?:到|至|—|-|->)\s*[\u4e00-\u9fa5]{2,12}", line):
                route_like += 1
        if route_like >= 2:
            return lines

        bullet_lines = []
        for line in lines:
            if re.match(r"^(?:@所有人|[\d一二三四五六七八九十]+[.、)]\s*)", line):
                continue
            bullet_lines.append(line)
        return bullet_lines if len(bullet_lines) > 1 else [text]

    @staticmethod
    def _split_inline_routes(text: str) -> list[str]:
        normalized = re.sub(r"[；;，,]+", " ", text.strip())
        if not normalized:
            return []
        route_count = len(
            re.findall(r"[\u4e00-\u9fa5A-Za-z0-9]{2,16}\s*(?:到|至|—|-|->)", normalized)
        )
        if route_count < 2:
            return [text.strip()]
        with_breaks = re.sub(
            r"(?<=[\d吨车])\s*(?=[\u4e00-\u9fa5A-Za-z0-9]{2,16}\s*(?:到|至|—|-|->))",
            "\n",
            normalized,
        )
        parts = [part.strip() for part in with_breaks.splitlines() if part.strip()]
        return parts if len(parts) > 1 else [text.strip()]
