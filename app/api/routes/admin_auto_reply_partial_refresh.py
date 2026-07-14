from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_markers import (
    _auto_reply_draft_marker_groups,
    _session_missing_reply_marker_session_id,
)
from app.models import FollowUp
from app.services.business_session_service import BusinessSessionService


def _refresh_partial_auto_reply_drafts_after_send(
    db: Session,
    follow_up: FollowUp,
) -> int:
    sent_session_ids = {
        session_id
        for marker_group in _auto_reply_draft_marker_groups(follow_up.content)
        if (session_id := _session_missing_reply_marker_session_id(marker_group)) is not None
    }
    if not sent_session_ids:
        return 0
    candidates = db.scalars(
        select(FollowUp).where(
            FollowUp.customer_id == follow_up.customer_id,
            FollowUp.status == "open",
            FollowUp.follow_type == "auto_reply",
            FollowUp.id != follow_up.id,
            FollowUp.content.like("%business_session:%:auto_reply_draft%"),
        )
    ).all()
    due_at = datetime.now(UTC).replace(tzinfo=None)
    refreshed = 0
    session_service = BusinessSessionService(db)
    for candidate in candidates:
        session_ids = BusinessSessionService._auto_reply_marker_session_ids(
            candidate.content or ""
        )
        if len(session_ids) <= 1:
            continue
        if not any(session_id in sent_session_ids for session_id in session_ids):
            continue
        if all(session_id in sent_session_ids for session_id in session_ids):
            continue
        if session_service._rewrite_auto_reply_follow_up_for_sessions(
            candidate,
            session_ids,
            due_at,
            excluded_session_ids=sent_session_ids,
        ):
            refreshed += 1
    if refreshed:
        db.flush()
    return refreshed
