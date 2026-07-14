from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_auto_reply_session_validation_state import (
    _active_session_missing_reply_ids,
    _close_session_missing_reply_follow_up,
    _session_missing_reply_target_sessions,
)
from app.models import FollowUp
from app.services.auto_reply_service import AutoReplyService
from app.services.business_session_service import BusinessSessionService


def _validate_session_missing_reply_before_send(
    db: Session,
    follow_up: FollowUp,
    session_ids: list[int],
) -> None:
    if not session_ids:
        return
    sessions = _session_missing_reply_target_sessions(db, follow_up, session_ids)
    if not sessions:
        return

    session_service = BusinessSessionService(db)
    auto_reply_service = AutoReplyService(db)
    for session in sessions:
        if session.status not in {"collecting", "ready"}:
            continue
        state = session.state or {}
        next_status = BusinessSessionService._next_session_status(
            session.session_type,
            state,
        )
        if session.status in {"collecting", "ready"} and session.status != next_status:
            session.status = next_status
        session_service.sync_session_follow_ups(session, state)
    db.flush()

    if follow_up.status != "open":
        raise HTTPException(status_code=409, detail="会话资料已补齐，自动追问草稿已关闭")

    active_session_ids, staff_replied_session_ids = _active_session_missing_reply_ids(
        db,
        follow_up,
        auto_reply_service,
        _admin_attr,
    )

    if active_session_ids:
        if staff_replied_session_ids == active_session_ids:
            _close_session_missing_reply_follow_up(
                follow_up,
                "客服已人工回复或追问客户，自动追问草稿已关闭。",
            )
            db.flush()
            raise HTTPException(status_code=409, detail="客服已人工回复或追问客户，自动追问草稿已关闭")
        if staff_replied_session_ids:
            session_service._rewrite_auto_reply_follow_up_for_sessions(
                follow_up,
                sorted(active_session_ids),
                datetime.now(UTC).replace(tzinfo=None),
                excluded_session_ids=staff_replied_session_ids,
            )
            db.flush()
        return

    _close_session_missing_reply_follow_up(follow_up, "相关会话资料已补齐，自动关闭。")
    db.flush()
    raise HTTPException(status_code=409, detail="会话资料已补齐，自动追问草稿已关闭")
