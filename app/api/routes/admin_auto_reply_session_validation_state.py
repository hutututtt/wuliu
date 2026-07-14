from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_markers import (
    _session_missing_reply_marker_session_ids,
)
from app.models import BusinessSession, FollowUp
from app.services.auto_reply_service import AutoReplyService
from app.services.session_completion import session_completion


def _session_missing_reply_target_sessions(
    db: Session,
    follow_up: FollowUp,
    session_ids: list[int],
) -> list[BusinessSession]:
    return [
        session
        for session_id in session_ids
        if (
            session := db.get(BusinessSession, session_id)
        )
        is not None
        and session.customer_id == follow_up.customer_id
    ]


def _close_session_missing_reply_follow_up(
    follow_up: FollowUp,
    reason: str,
) -> None:
    follow_up.status = "done"
    follow_up.completed_at = datetime.now(UTC).replace(tzinfo=None)
    follow_up.content = f"{follow_up.content or ''}\n{reason}".strip()


def _active_session_missing_reply_ids(
    db: Session,
    follow_up: FollowUp,
    auto_reply_service: AutoReplyService,
    admin_attr: Callable[[str, Any], Any],
) -> tuple[set[int], set[int]]:
    active_session_ids: set[int] = set()
    staff_replied_session_ids: set[int] = set()
    completion_fn = admin_attr("session_completion", session_completion)
    for session_id in _session_missing_reply_marker_session_ids(follow_up.content):
        session = db.get(BusinessSession, session_id)
        if session is None or session.customer_id != follow_up.customer_id:
            continue
        if session.status != "collecting":
            continue
        completion = completion_fn(session.session_type, session.state or {})
        missing_fields = completion.get("missing_fields") or []
        suggested_reply = completion.get("suggested_reply")
        if not missing_fields or not suggested_reply:
            continue
        active_session_ids.add(session.id)
        candidate = AutoReplyService._candidate_from_session(
            session,
            suggested_reply,
            missing_fields,
        )
        if auto_reply_service._has_staff_reply_after_auto_reply(
            candidate
        ) or auto_reply_service._has_manual_staff_missing_reply(candidate):
            staff_replied_session_ids.add(session.id)
    return active_session_ids, staff_replied_session_ids
