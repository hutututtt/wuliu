from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_message_queries import _message_stmt
from app.models import Customer, Message


def _message_export_items(
    db: Session,
    *,
    q: str | None,
    customer_id: int | None,
    classification: str | None,
    training_label: str | None,
    reply_only: bool,
) -> tuple[list[Message], dict[int, Customer]]:
    stmt = _message_stmt(
        q=q,
        customer_id=customer_id,
        classification=classification,
        training_label=training_label,
        reply_only=reply_only,
        db=db,
    )
    messages = list(db.scalars(stmt.order_by(Message.id.asc())).all())
    customer_ids = {message.customer_id for message in messages if message.customer_id}
    customers: dict[int, Customer] = {}
    if customer_ids:
        customers = {
            customer.id: customer
            for customer in db.scalars(select(Customer).where(Customer.id.in_(customer_ids))).all()
        }
    return messages, customers
