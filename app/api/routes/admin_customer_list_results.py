from sqlalchemy.orm import Session

from app.api.routes.admin_readers import customer_read as _customer_read
from app.api.routes.admin_readers import (
    message_read as _message_read,
    visible_message_items as _visible_message_items,
)
from app.models import Customer, Message
from app.schemas.customer import CustomerRead
from app.schemas.message import MessageRead


def _customer_read_rows(db: Session, customers: list[Customer]) -> list[CustomerRead]:
    return [_customer_read(db, item) for item in customers]


def _filter_customer_rows_by_reply(
    rows: list[CustomerRead],
    *,
    needs_reply: bool,
) -> list[CustomerRead]:
    if not needs_reply:
        return rows
    return [item for item in rows if item.needs_reply]


def _customer_list_rows(
    db: Session,
    customers: list[Customer],
    *,
    needs_reply: bool,
    limit: int,
    offset: int,
) -> list[CustomerRead]:
    rows = _filter_customer_rows_by_reply(
        _customer_read_rows(db, customers),
        needs_reply=needs_reply,
    )
    return rows[offset : offset + limit]


def _customer_message_rows(
    db: Session,
    messages: list[Message],
    *,
    visible_limit: int = 200,
) -> list[MessageRead]:
    return [
        _message_read(db, item)
        for item in _visible_message_items(messages)[:visible_limit]
    ]
