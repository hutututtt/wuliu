import sys
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_customer_reply_helpers import (
    _ensure_customer_can_receive_reply,
    _reply_content,
    _reply_error_status_code,
)
from app.api.routes.admin_customer_reply_results import (
    _customer_reply_failed_log_changes,
    _customer_reply_failed_summary,
    _customer_reply_log_changes,
    _customer_reply_summary,
)
from app.api.routes.admin_models import ReplyCreate
from app.api.routes.admin_readers import message_read as _message_read
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db
from app.models import Customer
from app.schemas.message import MessageRead

router = APIRouter()


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


@router.post("/customers/{customer_id}/reply", response_model=MessageRead)
async def reply_customer(
    customer_id: int, payload: ReplyCreate, db: Session = Depends(get_db)
) -> MessageRead:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    _ensure_customer_can_receive_reply(customer)
    content = _reply_content(payload.content)

    message, error_detail, follow_up_id = await _admin_attr(
        "_send_wecom_text_for_customer", None
    )(
        db,
        customer,
        content,
        match_id=payload.match_id,
        notice_target=payload.notice_target,
    )
    if error_detail:
        status_code = _reply_error_status_code(error_detail)
        _admin_attr("_log_operation", _log_operation)(
            db,
            action="reply_failed",
            entity_type="customer",
            entity_id=customer.id,
            summary=_customer_reply_failed_summary(customer.name or customer.id),
            changes=_customer_reply_failed_log_changes(
                error_detail,
                follow_up_id=follow_up_id,
                match_id=payload.match_id,
            ),
        )
        db.commit()
        raise HTTPException(status_code=status_code, detail=error_detail)
    closed_reply_failed_follow_ups = db.info.pop("closed_reply_failed_follow_ups", 0)
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="reply",
        entity_type="customer",
        entity_id=customer.id,
        summary=_customer_reply_summary(customer.name or customer.id),
        changes=_customer_reply_log_changes(
            message_id=message.id if message else None,
            match_id=payload.match_id,
            closed_reply_failed_follow_ups=closed_reply_failed_follow_ups,
        ),
    )
    db.commit()
    db.refresh(message)
    return _admin_attr("_message_read", _message_read)(db, message)
