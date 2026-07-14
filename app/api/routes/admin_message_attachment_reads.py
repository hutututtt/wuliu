from fastapi import Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.routes.admin_constants import ATTACHMENT_MESSAGE_TYPES
from app.api.routes.admin_message_list_results import _message_list_read
from app.api.routes.admin_readers import message_read_rows as _message_read_rows
from app.db.session import get_db
from app.models import Customer, Message
from app.schemas.message import MessageListRead


def list_attachment_messages(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    pending_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> MessageListRead:
    stmt = (
        select(Message)
        .outerjoin(Customer, Message.customer_id == Customer.id)
        .where(
            Message.sender_type == "customer",
            Message.msg_type.in_(ATTACHMENT_MESSAGE_TYPES),
        )
    )
    if pending_only:
        stmt = stmt.where(
            or_(Message.processed_content.is_(None), Message.processed_content == "")
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = _message_read_rows(
        db,
        list(
            db.scalars(
                stmt.order_by(Message.created_at.desc()).offset(offset).limit(limit)
            ).all()
        ),
    )
    return _message_list_read(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )
