from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import WeComGroupChat, WeComGroupMember
from app.services.wecom_audit_client import WeComAuditClient
from app.services.wecom_audit_store import load_latest_audit_sync
from app.services.wecom_audit_sync import WeComAuditSyncService
from app.services.wecom_group_sync import WeComGroupSyncService

router = APIRouter()


@router.get("/status")
def get_audit_status(db: Session = Depends(get_db)) -> dict:
    latest = load_latest_audit_sync()
    return {
        "enabled": settings.wecom_audit_enabled,
        "secret_configured": bool(settings.wecom_audit_secret),
        "private_key_configured": bool(settings.wecom_audit_private_key_path),
        "public_key_version": settings.wecom_audit_public_key_version,
        "contact_secret_configured": bool(settings.wecom_contact_secret),
        "sample_path": settings.wecom_audit_sample_path,
        "state": WeComAuditSyncService(db).status(),
        "latest_sync": latest,
    }


@router.get("/sdk/check")
def check_audit_sdk() -> dict:
    try:
        return WeComAuditClient().check_sdk()
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load audit SDK: {exc}") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/sync")
def sync_audit_messages(
    limit: int = 100,
    max_pages: int = 3,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return WeComAuditSyncService(db).sync(limit=limit, max_pages=max_pages)
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/groups/sync")
def sync_group_chats(
    limit: int = 100,
    max_pages: int = 5,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return WeComGroupSyncService(db).sync(limit=limit, max_pages=max_pages)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/groups")
def list_group_chats(db: Session = Depends(get_db)) -> dict:
    groups = db.scalars(select(WeComGroupChat).order_by(WeComGroupChat.updated_at.desc())).all()
    return {
        "items": [
            {
                "roomid": group.roomid,
                "name": group.name,
                "owner_userid": group.owner_userid,
                "group_type": group.group_type,
                "member_count": group.member_count,
                "last_message_at": group.last_message_at.isoformat()
                if group.last_message_at
                else None,
                "last_synced_at": group.last_synced_at.isoformat()
                if group.last_synced_at
                else None,
            }
            for group in groups
        ]
    }


@router.get("/groups/{roomid}/members")
def list_group_members(roomid: str, db: Session = Depends(get_db)) -> dict:
    members = db.scalars(
        select(WeComGroupMember)
        .where(WeComGroupMember.roomid == roomid)
        .order_by(WeComGroupMember.member_type, WeComGroupMember.name)
    ).all()
    return {
        "roomid": roomid,
        "items": [
            {
                "member_id": member.member_id,
                "member_type": member.member_type,
                "name": member.name,
                "userid": member.userid,
                "external_userid": member.external_userid,
                "join_time": member.join_time.isoformat() if member.join_time else None,
            }
            for member in members
        ],
    }
