from typing import Any, Callable

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_models import SessionMissingReplyDraftItem
from app.api.routes.admin_session_missing_reply_items import (
    _session_missing_reply_error_items,
    _session_missing_reply_success_items,
)
from app.models import Customer


def _session_missing_reply_items_for_customer(
    db: Session,
    *,
    customer_id: int,
    candidates: list[Any],
    admin_attr: Callable[[str, Any], Any],
) -> list[SessionMissingReplyDraftItem]:
    try:
        opened = admin_attr("_open_session_missing_reply_draft_candidates", None)(
            db, candidates
        )
    except HTTPException as exc:
        return _session_missing_reply_error_items(
            candidates=candidates,
            customer_id=customer_id,
            error=str(exc.detail),
        )
    customer = db.get(Customer, customer_id)
    return _session_missing_reply_success_items(
        opened=opened,
        customer=customer,
        customer_id=customer_id,
    )
