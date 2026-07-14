from dataclasses import dataclass
from typing import Any, Callable

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Customer, FollowUp


@dataclass(frozen=True)
class _AutoReplySendContext:
    follow_up: FollowUp
    customer: Customer
    match_id: int | None
    notice_target: str | None
    session_ids: list[int]


def _auto_reply_send_context(
    db: Session,
    follow_up_id: int,
    admin_attr: Callable[[str, Any], Any],
) -> _AutoReplySendContext:
    follow_up = db.get(FollowUp, follow_up_id)
    if follow_up is None:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    if follow_up.follow_type != "auto_reply":
        raise HTTPException(status_code=409, detail="Follow-up is not an auto reply draft")
    if follow_up.status != "open":
        raise HTTPException(status_code=409, detail="Follow-up is not open")
    customer = db.get(Customer, follow_up.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    match_id, notice_target = admin_attr("_match_missing_reply_context", None)(
        follow_up.content
    )
    session_ids = admin_attr("_session_missing_reply_marker_session_ids", None)(
        follow_up.content
    )
    return _AutoReplySendContext(
        follow_up=follow_up,
        customer=customer,
        match_id=match_id,
        notice_target=notice_target,
        session_ids=session_ids,
    )
