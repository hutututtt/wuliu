from sqlalchemy.orm import Session

from app.api.routes.admin_customer_readers import customer_message_brief
from app.api.routes.admin_message_records import business_records_for_message
from app.models import Message
from app.schemas.message import MessageRead


def message_read(db: Session, message: Message) -> MessageRead:
    name, phone, avatar_url = customer_message_brief(db, message.customer_id)
    data = MessageRead.model_validate(message).model_dump()
    data.update(
        {
            "customer_name": name,
            "customer_phone": phone,
            "customer_avatar_url": avatar_url,
            "business_records": business_records_for_message(db, message),
        }
    )
    return MessageRead(**data)


def message_read_rows(db: Session, messages: list[Message]) -> list[MessageRead]:
    return [message_read(db, item) for item in messages]
