from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_message_pending_replies import (
    _pending_reply_customer_count,
    _pending_reply_customer_ids,
)
from app.api.routes.admin_message_reply_query_filters import (
    _apply_message_reply_only_filter,
)
from app.api.routes.admin_message_search_filters import (
    _apply_message_classification_filter,
    _apply_message_search_filter,
)
from app.api.routes.admin_message_training_query_filters import (
    _apply_message_training_label_filter,
)
from app.models import Customer, Message


def _message_stmt(
    *,
    q: str | None = None,
    customer_id: int | None = None,
    classification: str | None = None,
    training_label: str | None = None,
    reply_only: bool = False,
    db: Session,
):
    stmt = select(Message).outerjoin(Customer, Message.customer_id == Customer.id)
    if customer_id:
        stmt = stmt.where(Message.customer_id == customer_id)
    stmt = _apply_message_classification_filter(stmt, classification)
    stmt = _apply_message_training_label_filter(stmt, training_label)
    stmt = _apply_message_search_filter(stmt, q)
    return _apply_message_reply_only_filter(stmt, reply_only=reply_only, db=db)
