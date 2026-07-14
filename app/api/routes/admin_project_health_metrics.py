from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.routes.admin_constants import ATTACHMENT_MESSAGE_TYPES
from app.api.routes.admin_project_health_metric_counts import _metric_count
from app.models import BusinessSession, FollowUp, MatchRecord, Message


def _project_health_metrics(db: Session) -> dict[str, int]:
    non_text_messages = _metric_count(
        db,
        select(func.count())
        .select_from(Message)
        .where(Message.msg_type.in_(ATTACHMENT_MESSAGE_TYPES)),
    )
    pending_attachment_messages = _metric_count(
        db,
        select(func.count())
        .select_from(Message)
        .where(
            Message.msg_type.in_(ATTACHMENT_MESSAGE_TYPES),
            or_(Message.processed_content.is_(None), Message.processed_content == ""),
        ),
    )
    recognized_voice_messages = _metric_count(
        db,
        select(func.count())
        .select_from(Message)
        .where(
            Message.msg_type == "voice",
            Message.processed_content.is_not(None),
            Message.processed_content != "",
        ),
    )
    open_reply_failures = _metric_count(
        db,
        select(func.count())
        .select_from(FollowUp)
        .where(
            FollowUp.status == "open",
            FollowUp.follow_type.in_(["reply_failed", "notice_blocked"]),
        ),
    )
    total_messages = _metric_count(db, select(func.count()).select_from(Message))
    ready_sessions = _metric_count(
        db,
        select(func.count()).select_from(BusinessSession).where(BusinessSession.status == "ready"),
    )
    collecting_sessions = _metric_count(
        db,
        select(func.count())
        .select_from(BusinessSession)
        .where(BusinessSession.status == "collecting"),
    )
    active_matches = _metric_count(
        db,
        select(func.count())
        .select_from(MatchRecord)
        .where(MatchRecord.status.in_(["recommended", "confirmed"])),
    )
    return {
        "non_text_messages": int(non_text_messages),
        "pending_attachment_messages": int(pending_attachment_messages),
        "recognized_voice_messages": int(recognized_voice_messages),
        "open_reply_failures": int(open_reply_failures),
        "total_messages": int(total_messages),
        "ready_sessions": int(ready_sessions),
        "collecting_sessions": int(collecting_sessions),
        "active_matches": int(active_matches),
    }
