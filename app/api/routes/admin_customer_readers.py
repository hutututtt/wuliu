from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Customer, Message
from app.schemas.customer import CustomerRead


def latest_message_for_customer(db: Session, customer_id: int) -> Message | None:
    return db.scalar(
        select(Message)
        .where(Message.customer_id == customer_id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(1)
    )


def customer_read(db: Session, customer: Customer) -> CustomerRead:
    latest_message = latest_message_for_customer(db, customer.id)
    data = CustomerRead.model_validate(customer).model_dump()
    if latest_message:
        data.update(
            {
                "latest_message_at": latest_message.created_at,
                "latest_message_content": latest_message.content,
                "latest_message_sender_type": latest_message.sender_type,
                "needs_reply": latest_message.sender_type == "customer",
            }
        )
    return CustomerRead(**data)


def customer_brief(db: Session, customer_id: int | None) -> tuple[str | None, str | None]:
    if not customer_id:
        return None, None
    customer = db.get(Customer, customer_id)
    if not customer:
        return None, None
    return customer.name, customer.phone


def customer_message_brief(
    db: Session, customer_id: int | None
) -> tuple[str | None, str | None, str | None]:
    if not customer_id:
        return None, None, None
    customer = db.get(Customer, customer_id)
    if not customer:
        return None, None, None
    return customer.name, customer.phone, customer.avatar_url
