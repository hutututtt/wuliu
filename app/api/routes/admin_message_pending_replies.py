from sqlalchemy.orm import Session

from app.api.routes.admin_message_latest_by_customer import _latest_messages_by_customer


def _pending_reply_customer_count(db: Session) -> int:
    return sum(
        1
        for message in _latest_messages_by_customer(db).values()
        if message.sender_type == "customer"
    )


def _pending_reply_customer_ids(db: Session) -> set[int]:
    return {
        customer_id
        for customer_id, message in _latest_messages_by_customer(db).items()
        if message.sender_type == "customer"
    }
