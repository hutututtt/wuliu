from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_send_context import _AutoReplySendContext
from app.api.routes.admin_auto_reply_send_results import (
    _auto_reply_send_read,
    _auto_reply_success_log_changes,
    _auto_reply_success_summary,
)
from app.api.routes.admin_models import FollowUpReplySendRead
from app.api.routes.admin_utils import log_operation as _log_operation
from app.models import Message
from app.services.auto_reply_service import release_auto_reply_send_locks


def _complete_auto_reply_send(
    db: Session,
    context: _AutoReplySendContext,
    content: str,
    message: Message | None,
    lock_keys: list[str],
    *,
    admin_attr: Callable[[str, Any], Any],
) -> FollowUpReplySendRead:
    follow_up = context.follow_up
    completed_at = datetime.now(UTC).replace(tzinfo=None)
    follow_up.status = "done"
    follow_up.completed_at = completed_at
    follow_up.content = (
        f"{follow_up.content or ''}\n已从跟进页发送自动追问，消息ID：{message.id if message else '-'}。"
    ).strip()
    seeded_session_id = admin_attr("_seed_match_missing_reply_session", None)(
        db,
        customer_id=context.customer.id,
        match_id=context.match_id,
        notice_target=context.notice_target,
        last_message_id=message.id if message else None,
    )
    recorded_sent_history = admin_attr("_record_sent_auto_reply_history", None)(
        db,
        customer_id=context.customer.id,
        content=content,
        marker_block="\n".join(
            sorted(admin_attr("_auto_reply_draft_markers", None)(follow_up.content))
        ),
    )
    refreshed_partial_follow_ups = admin_attr(
        "_refresh_partial_auto_reply_drafts_after_send", None
    )(db, follow_up)
    closed_duplicate_follow_ups = admin_attr("_close_duplicate_auto_reply_drafts", None)(
        db, follow_up
    )
    admin_attr("release_auto_reply_send_locks", release_auto_reply_send_locks)(
        db, lock_keys
    )
    admin_attr("_log_operation", _log_operation)(
        db,
        action="send_auto_reply",
        entity_type="follow_up",
        entity_id=follow_up.id,
        summary=_auto_reply_success_summary(follow_up.title),
        changes=_auto_reply_success_log_changes(
            customer_id=context.customer.id,
            message_id=message.id if message else None,
            content=content,
            match_id=context.match_id,
            notice_target=context.notice_target,
            seeded_session_id=seeded_session_id,
            closed_duplicate_follow_ups=closed_duplicate_follow_ups,
            refreshed_partial_follow_ups=refreshed_partial_follow_ups,
            recorded_sent_history=recorded_sent_history,
        ),
    )
    db.commit()
    return _auto_reply_send_read(
        follow_up_id=follow_up.id,
        customer_id=context.customer.id,
        message_id=message.id if message else None,
    )
