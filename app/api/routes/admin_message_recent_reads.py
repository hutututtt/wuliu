from fastapi import Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_readers import (
    message_read_rows as _message_read_rows,
    visible_message_items as _visible_message_items,
)
from app.db.session import get_db
from app.models import Message
from app.schemas.message import MessageRead


def list_recent_messages(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[MessageRead]:
    messages = db.scalars(select(Message).order_by(Message.created_at.desc()).limit(limit * 3)).all()
    return _message_read_rows(db, _visible_message_items(messages)[:limit])
