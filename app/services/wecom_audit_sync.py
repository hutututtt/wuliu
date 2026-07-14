import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import WeComAuditState
from app.services.message_ingest import MessageIngestService
from app.services.wecom_audit_client import WeComAuditClient
from app.services.wecom_audit_store import save_latest_audit_sync

logger = logging.getLogger(__name__)


class WeComAuditSyncService:
    cursor_key = "default"

    def __init__(self, db: Session) -> None:
        self.db = db
        self.client = WeComAuditClient()
        self.ingest = MessageIngestService(db)

    def sync(self, *, limit: int = 100, max_pages: int = 3) -> dict[str, Any]:
        state = self._get_state()
        started_seq = state.last_seq
        total_messages = 0
        parsed_messages = 0
        message_samples: list[dict[str, Any]] = []
        max_seq = started_seq

        try:
            for _ in range(max_pages):
                payload = self.client.get_chat_data(max_seq, limit=limit)
                if payload.get("errcode") not in (None, 0):
                    raise RuntimeError(f"WeCom audit get chat data failed: {payload}")
                rows = payload.get("chatdata") or payload.get("chat_data") or []
                if not rows:
                    break
                for row in rows:
                    plain = self.client.decrypt_message(row)
                    seq = _message_seq(plain, row)
                    if seq is not None:
                        max_seq = max(max_seq, seq)
                    if len(message_samples) < 8:
                        message_samples.append(_message_sample(plain))
                    message = self.ingest.ingest_audit_message(plain)
                    total_messages += 1
                    if message and message.classification:
                        parsed_messages += 1
                if len(rows) < limit:
                    break
            state.last_seq = max_seq
            state.last_success_at = datetime.now(UTC)
            state.last_error = None
            self.db.commit()
            result = {
                "status": "ok",
                "started_seq": started_seq,
                "last_seq": max_seq,
                "messages": total_messages,
                "parsed_messages": parsed_messages,
                "message_samples": message_samples,
            }
            save_latest_audit_sync({**result, "updated_at": datetime.now(UTC).isoformat()})
            return result
        except Exception as exc:
            logger.exception("WeCom audit sync failed")
            state.last_error = str(exc)
            state.last_error_at = datetime.now(UTC)
            self.db.commit()
            save_latest_audit_sync(
                {
                    "status": "error",
                    "updated_at": datetime.now(UTC).isoformat(),
                    "started_seq": started_seq,
                    "last_seq": state.last_seq,
                    "error": str(exc),
                }
            )
            raise

    def status(self) -> dict[str, Any]:
        state = self._get_state()
        return {
            "last_seq": state.last_seq,
            "last_success_at": state.last_success_at.isoformat()
            if state.last_success_at
            else None,
            "last_error_at": state.last_error_at.isoformat() if state.last_error_at else None,
            "last_error": state.last_error,
        }

    def _get_state(self) -> WeComAuditState:
        state = self.db.scalar(
            select(WeComAuditState).where(WeComAuditState.cursor_key == self.cursor_key)
        )
        if state:
            return state
        state = WeComAuditState(cursor_key=self.cursor_key, last_seq=0)
        self.db.add(state)
        self.db.commit()
        self.db.refresh(state)
        return state


def _message_seq(plain: dict[str, Any], row: dict[str, Any]) -> int | None:
    value = plain.get("seq") or row.get("seq") or row.get("msgseq")
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _message_sample(message: dict[str, Any]) -> dict[str, Any]:
    return {
        "seq": message.get("seq"),
        "msgid": message.get("msgid"),
        "action": message.get("action"),
        "from": message.get("from"),
        "roomid": message.get("roomid"),
        "msgtype": message.get("msgtype"),
        "content": (message.get("text") or {}).get("content") or message.get("content"),
    }
