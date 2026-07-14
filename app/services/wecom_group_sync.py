import asyncio
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import WeComGroupChat, WeComGroupMember
from app.services.wecom_client import WeComClient


class WeComGroupSyncService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.client = WeComClient()

    def sync(self, *, limit: int = 100, max_pages: int = 5) -> dict[str, Any]:
        if not settings.wecom_contact_secret:
            return {
                "status": "missing_config",
                "message": "WECOM_CONTACT_SECRET is required to sync customer groups.",
            }
        return asyncio.run(self._sync_async(limit=limit, max_pages=max_pages))

    async def _sync_async(self, *, limit: int, max_pages: int) -> dict[str, Any]:
        cursor: str | None = None
        groups_seen = 0
        groups_updated = 0
        members_seen = 0

        for _ in range(max_pages):
            payload = await self.client.list_group_chats(cursor=cursor, limit=limit)
            group_list = payload.get("group_chat_list") or []
            for item in group_list:
                chat_id = item.get("chat_id")
                if not chat_id:
                    continue
                detail = await self.client.get_group_chat(chat_id)
                group_payload = detail.get("group_chat") or {}
                if self._upsert_group(group_payload or item):
                    groups_updated += 1
                members_seen += self._replace_members(chat_id, group_payload.get("member_list") or [])
                groups_seen += 1

            cursor = payload.get("next_cursor")
            if not cursor:
                break

        self.db.commit()
        return {
            "status": "ok",
            "groups_seen": groups_seen,
            "groups_updated": groups_updated,
            "members_seen": members_seen,
        }

    def _upsert_group(self, payload: dict[str, Any]) -> bool:
        roomid = payload.get("chat_id") or payload.get("roomid")
        if not roomid:
            return False
        group = self.db.scalar(select(WeComGroupChat).where(WeComGroupChat.roomid == roomid))
        if not group:
            group = WeComGroupChat(roomid=roomid)
            self.db.add(group)
        group.name = payload.get("name") or group.name
        group.owner_userid = payload.get("owner") or payload.get("owner_userid")
        members = payload.get("member_list") or []
        group.member_count = len(members) if members else payload.get("member_count")
        group.notice = payload.get("notice")
        group.last_synced_at = datetime.now(UTC)
        return True

    def _replace_members(self, roomid: str, members: list[dict[str, Any]]) -> int:
        if not members:
            return 0
        self.db.execute(delete(WeComGroupMember).where(WeComGroupMember.roomid == roomid))
        for member in members:
            member_id = (
                member.get("userid")
                or member.get("external_userid")
                or member.get("member_id")
                or member.get("unionid")
            )
            if not member_id:
                continue
            member_type = "customer" if member.get("type") == 2 or member.get("external_userid") else "staff"
            self.db.add(
                WeComGroupMember(
                    roomid=roomid,
                    member_id=member_id,
                    member_type=member_type,
                    name=member.get("name"),
                    userid=member.get("userid"),
                    external_userid=member.get("external_userid"),
                    join_time=_from_timestamp(member.get("join_time")),
                )
            )
        return len(members)


def _from_timestamp(value: Any) -> datetime | None:
    try:
        return datetime.fromtimestamp(int(value), UTC) if value is not None else None
    except (TypeError, ValueError, OSError):
        return None
