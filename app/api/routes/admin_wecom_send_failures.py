from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.models import Customer, Message

WeComSendResult = tuple[Message | None, dict | None, int | None]


def _wecom_send_failure_result(
    db: Session,
    customer: Customer,
    detail: dict,
    content: str,
    *,
    match_id: int | None,
    notice_target: str | None,
    create_follow_up: bool,
    admin_attr: Callable[[str, Any], Any],
) -> WeComSendResult:
    follow_up = (
        admin_attr("_ensure_reply_failed_follow_up", None)(
            db,
            customer,
            detail,
            content,
            match_id=match_id,
            notice_target=notice_target,
        )
        if create_follow_up
        else None
    )
    return None, detail, follow_up.id if follow_up else None


def _wecom_send_exception_result(
    db: Session,
    customer: Customer,
    detail: dict,
    content: str,
    *,
    match_id: int | None,
    notice_target: str | None,
    admin_attr: Callable[[str, Any], Any],
) -> WeComSendResult:
    return _wecom_send_failure_result(
        db,
        customer,
        detail,
        content,
        match_id=match_id,
        notice_target=notice_target,
        create_follow_up=True,
        admin_attr=admin_attr,
    )
