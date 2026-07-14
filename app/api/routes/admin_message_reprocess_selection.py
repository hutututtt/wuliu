from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.routes.admin_message_queries import _message_stmt
from app.models import Message


def _reprocess_candidate_stmt(
    *,
    q: str | None,
    customer_id: int | None,
    classification: str | None,
    training_label: str | None,
    reply_only: bool,
    db: Session,
):
    return _message_stmt(
        q=q,
        customer_id=customer_id,
        classification=classification,
        training_label=training_label,
        reply_only=reply_only,
        db=db,
    ).where(
        Message.sender_type == "customer",
        or_(Message.content.is_not(None), Message.processed_content.is_not(None)),
    )


def _reprocess_filters_applied(
    *,
    q: str | None,
    customer_id: int | None,
    classification: str | None,
    training_label: str | None,
    reply_only: bool,
) -> bool:
    return bool(q or customer_id or classification or training_label or reply_only)
