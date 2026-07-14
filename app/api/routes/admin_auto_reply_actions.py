from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_auto_reply_send_context import _auto_reply_send_context
from app.api.routes.admin_auto_reply_send_failure_actions import (
    _handle_auto_reply_send_failure,
)
from app.api.routes.admin_auto_reply_send_success_actions import (
    _complete_auto_reply_send,
)
from app.api.routes.admin_auto_reply_send_validation_actions import (
    _validate_auto_reply_before_send,
)
from app.api.routes.admin_models import FollowUpReplySendRead
from app.db.session import get_db
from app.services.auto_reply_service import (
    acquire_auto_reply_send_locks,
)

router = APIRouter()


@router.post("/follow-ups/{follow_up_id}/send-auto-reply", response_model=FollowUpReplySendRead)
async def send_follow_up_auto_reply(
    follow_up_id: int,
    db: Session = Depends(get_db),
) -> FollowUpReplySendRead:
    context = _auto_reply_send_context(db, follow_up_id, _admin_attr)
    follow_up = context.follow_up
    customer = context.customer
    match_id = context.match_id
    notice_target = context.notice_target
    _validate_auto_reply_before_send(db, context, admin_attr=_admin_attr)
    content = _admin_attr("_auto_reply_follow_up_suggested_text", None)(follow_up.content)
    if not content:
        raise HTTPException(status_code=409, detail="Follow-up has no suggested reply content")
    locked, lock_keys = _admin_attr(
        "acquire_auto_reply_send_locks", acquire_auto_reply_send_locks
    )(
        db,
        customer_id=customer.id,
        markers=_admin_attr("_auto_reply_draft_markers", None)(follow_up.content),
    )
    if not locked:
        raise HTTPException(status_code=409, detail="自动追问正在发送中，请稍后刷新")
    message, error_detail, failed_follow_up_id = await _admin_attr(
        "_send_wecom_text_for_customer", None
    )(
        db,
        customer,
        content,
        match_id=match_id,
        notice_target=notice_target,
        message_classification="auto_reply",
        mark_notice_sent=False,
        create_missing_follow_up=True,
    )
    if error_detail:
        _handle_auto_reply_send_failure(
            db,
            context,
            error_detail,
            failed_follow_up_id,
            lock_keys,
            admin_attr=_admin_attr,
        )

    return _complete_auto_reply_send(
        db,
        context,
        content=content,
        message=message,
        lock_keys=lock_keys,
        admin_attr=_admin_attr,
    )
