from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Message


def _latest_messages_by_customer(db: Session) -> dict[int, Message]:
    latest_by_customer: dict[int, Message] = {}
    for message in db.scalars(
        select(Message)
        .where(Message.customer_id.is_not(None))
        .order_by(Message.customer_id.asc(), Message.created_at.asc(), Message.id.asc())
    ).all():
        latest_by_customer[int(message.customer_id)] = message
    return latest_by_customer
