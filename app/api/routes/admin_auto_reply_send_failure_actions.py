from collections.abc import Callable
from typing import Any, NoReturn

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_send_context import _AutoReplySendContext
from app.api.routes.admin_auto_reply_send_results import (
    _auto_reply_failure_log_changes,
    _auto_reply_failure_status_code,
    _auto_reply_failure_summary,
)
from app.api.routes.admin_utils import log_operation as _log_operation
from app.services.auto_reply_service import release_auto_reply_send_locks


def _handle_auto_reply_send_failure(
    db: Session,
    context: _AutoReplySendContext,
    error_detail: dict[str, Any],
    failed_follow_up_id: int | None,
    lock_keys: list[str],
    *,
    admin_attr: Callable[[str, Any], Any],
) -> NoReturn:
    admin_attr("release_auto_reply_send_locks", release_auto_reply_send_locks)(
        db, lock_keys
    )
    admin_attr("_log_operation", _log_operation)(
        db,
        action="send_auto_reply_failed",
        entity_type="follow_up",
        entity_id=context.follow_up.id,
        summary=_auto_reply_failure_summary(context.follow_up.title),
        changes=_auto_reply_failure_log_changes(
            error_detail,
            customer_id=context.customer.id,
            failed_follow_up_id=failed_follow_up_id,
            match_id=context.match_id,
            notice_target=context.notice_target,
        ),
    )
    db.commit()
    raise HTTPException(
        status_code=_auto_reply_failure_status_code(error_detail),
        detail=error_detail,
    )
