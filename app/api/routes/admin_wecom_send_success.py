from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_notice_helpers import mark_match_notice as _mark_match_notice
from app.api.routes.admin_wecom_sent_messages import _wecom_sent_text_message
from app.models import Customer, Message


def _record_wecom_send_success(
    db: Session,
    customer: Customer,
    content: str,
    result: dict,
    *,
    message_classification: str,
    mark_notice_sent: bool,
    match_id: int | None,
    notice_target: str | None,
    admin_attr: Callable[[str, Any], Any],
) -> Message:
    message = _wecom_sent_text_message(
        customer,
        content,
        result,
        message_classification=message_classification,
    )
    db.add(message)
    db.flush()
    closed_reply_failed_follow_ups = admin_attr("_close_reply_failed_follow_ups", None)(
        db,
        customer.id,
        match_id=match_id,
        notice_target=notice_target,
    )
    db.info["closed_reply_failed_follow_ups"] = (
        db.info.get("closed_reply_failed_follow_ups", 0)
        + closed_reply_failed_follow_ups
    )
    if mark_notice_sent and match_id and notice_target:
        admin_attr("_mark_match_notice", _mark_match_notice)(
            db,
            match_id,
            notice_target,
            "sent",
            content,
            message.id,
        )
    return message
