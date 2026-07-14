from collections.abc import Callable
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_send_context import _AutoReplySendContext
from app.api.routes.admin_auto_reply_send_results import (
    _auto_reply_skip_stale_log_changes,
    _auto_reply_skip_stale_summary,
)
from app.api.routes.admin_utils import log_operation as _log_operation


def _validate_auto_reply_before_send(
    db: Session,
    context: _AutoReplySendContext,
    *,
    admin_attr: Callable[[str, Any], Any],
) -> None:
    try:
        admin_attr("_validate_match_missing_reply_before_send", None)(
            db, context.follow_up, context.match_id, context.notice_target
        )
        admin_attr("_validate_session_missing_reply_before_send", None)(
            db, context.follow_up, context.session_ids
        )
    except HTTPException as exc:
        if exc.status_code == 409 and (
            (context.match_id and context.notice_target) or context.session_ids
        ):
            admin_attr("_log_operation", _log_operation)(
                db,
                action="skip_stale_auto_reply",
                entity_type="follow_up",
                entity_id=context.follow_up.id,
                summary=_auto_reply_skip_stale_summary(context.follow_up.title),
                changes=_auto_reply_skip_stale_log_changes(
                    customer_id=context.customer.id,
                    match_id=context.match_id,
                    notice_target=context.notice_target,
                    session_ids=context.session_ids,
                    reason=exc.detail,
                ),
            )
            db.commit()
        raise
