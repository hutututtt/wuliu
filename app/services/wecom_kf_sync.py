import asyncio
import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.redis import redis_client
from app.services.message_ingest import MessageIngestService
from app.services.wecom_client import WeComClient
from app.services.wecom_kf_event_store import load_latest_kf_event
from app.services.wecom_sync_store import save_latest_kf_sync

logger = logging.getLogger(__name__)

KF_EVENT_TOKEN_MAX_AGE_SECONDS = 240


class WeComKfSyncService:
    cursor_key = "wecom:kf:cursor"

    def __init__(self, db: Session) -> None:
        self.db = db
        self.client = WeComClient()
        self.ingest = MessageIngestService(db)

    def sync(
        self,
        *,
        token: str | None = None,
        cursor: str | None = None,
        open_kfid: str | None = None,
        limit: int = 1000,
        max_pages: int = 3,
    ) -> dict[str, Any]:
        token_to_use = token or load_latest_kf_event().get("token")
        open_kfid_to_use = open_kfid or load_latest_kf_event().get("open_kfid")
        try:
            result = asyncio.run(
                self._sync_async(
                    token=token,
                    cursor=cursor,
                    open_kfid=open_kfid,
                    limit=limit,
                    max_pages=max_pages,
                )
            )
        except Exception as exc:
            save_latest_kf_sync(
                {
                    "status": "error",
                    "updated_at": datetime.now(UTC).isoformat(),
                    "token": token_to_use,
                    "open_kfid": open_kfid_to_use,
                    "error": str(exc),
                }
            )
            raise

        save_latest_kf_sync(
            {
                "status": "ok",
                "updated_at": datetime.now(UTC).isoformat(),
                "token": token_to_use,
                "open_kfid": open_kfid_to_use,
                **result,
            }
        )
        return result

    async def _sync_async(
        self,
        *,
        token: str | None,
        cursor: str | None,
        open_kfid: str | None,
        limit: int,
        max_pages: int,
    ) -> dict[str, Any]:
        current_cursor = cursor if cursor is not None else (None if token else self._get_cursor())
        latest_event = load_latest_kf_event()
        event_token = token or (
            None
            if current_cursor or not _is_fresh_kf_event(latest_event)
            else latest_event.get("token")
        )
        event_open_kfid = open_kfid or latest_event.get("open_kfid")
        total_messages = 0
        external_userids: set[str] = set()
        last_payload: dict[str, Any] = {}
        message_samples: list[dict[str, Any]] = []

        for _ in range(max_pages):
            payload = await self.client.sync_kf_messages(
                cursor=current_cursor,
                token=event_token,
                limit=limit,
                open_kfid=event_open_kfid,
            )
            last_payload = payload
            messages = payload.get("msg_list") or payload.get("message_list") or []
            for message in messages:
                if len(message_samples) < 8:
                    message_samples.append(_message_sample(message))
                self.ingest.ingest_kf_message(message)
                if external_userid := message.get("external_userid"):
                    external_userids.add(external_userid)
            total_messages += len(messages)

            next_cursor = payload.get("next_cursor")
            if next_cursor:
                self._set_cursor(next_cursor)
                current_cursor = next_cursor
            if not payload.get("has_more"):
                break

        updated_customers = await self._sync_customer_profiles(sorted(external_userids))
        return {
            "status": "ok",
            "messages": total_messages,
            "customers_seen": len(external_userids),
            "customers_updated": updated_customers,
            "next_cursor": last_payload.get("next_cursor"),
            "has_more": bool(last_payload.get("has_more")),
            "message_samples": message_samples,
        }

    async def _sync_customer_profiles(self, external_userids: list[str]) -> int:
        updated = 0
        for start in range(0, len(external_userids), 100):
            batch = external_userids[start : start + 100]
            payload = await self.client.batch_get_kf_customers(batch)
            customers = payload.get("customer_list") or payload.get("customers") or []
            for customer_payload in customers:
                external_userid = customer_payload.get("external_userid")
                if not external_userid:
                    continue
                if self.ingest.update_customer_profile(external_userid, customer_payload):
                    updated += 1
        return updated

    def _get_cursor(self) -> str | None:
        try:
            return redis_client.get(self.cursor_key)
        except Exception as exc:
            logger.warning("Redis unavailable while reading WeCom cursor: %s", exc)
            return None

    def _set_cursor(self, cursor: str) -> None:
        try:
            redis_client.set(self.cursor_key, cursor)
        except Exception as exc:
            logger.warning("Redis unavailable while storing WeCom cursor: %s", exc)


def _is_fresh_kf_event(event: dict[str, Any]) -> bool:
    raw_event = event.get("raw_event") or {}
    create_time = raw_event.get("CreateTime")
    if not create_time:
        return False
    try:
        age_seconds = datetime.now(UTC).timestamp() - int(create_time)
        return 0 <= age_seconds <= KF_EVENT_TOKEN_MAX_AGE_SECONDS
    except (TypeError, ValueError):
        return False


def _message_sample(message: dict[str, Any]) -> dict[str, Any]:
    event = message.get("event") or {}
    return {
        "msgid": message.get("msgid"),
        "send_time": message.get("send_time"),
        "msgtype": message.get("msgtype"),
        "external_userid": message.get("external_userid") or event.get("external_userid"),
        "event_type": event.get("event_type"),
        "content": (message.get("text") or {}).get("content"),
    }
