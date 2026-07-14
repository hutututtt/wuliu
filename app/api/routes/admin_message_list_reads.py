from fastapi import Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.admin_message_queries import _message_stmt
from app.api.routes.admin_message_list_results import _message_list_read
from app.api.routes.admin_readers import (
    message_read_rows as _message_read_rows,
    visible_message_items as _visible_message_items,
)
from app.db.session import get_db
from app.models import Message
from app.schemas.message import MessageListRead


def list_messages(
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    q: str | None = None,
    customer_id: int | None = None,
    classification: str | None = None,
    training_label: str | None = None,
    reply_only: bool = False,
    db: Session = Depends(get_db),
) -> MessageListRead:
    stmt = _message_stmt(
        q=q,
        customer_id=customer_id,
        classification=classification,
        training_label=training_label,
        reply_only=reply_only,
        db=db,
    )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    raw_items = db.scalars(
        stmt.order_by(Message.created_at.desc()).offset(offset).limit(limit * 3)
    ).all()
    items = _message_read_rows(db, _visible_message_items(raw_items)[:limit])
    return _message_list_read(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )
