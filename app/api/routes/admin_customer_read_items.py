from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_customer_queries import (
    _customer_stmt,
    _filter_customers_by_terms,
)
from app.models import Customer, Message


def _customer_list_items(
    db: Session,
    *,
    q: str | None,
    customer_type: str | None,
    source_channel: str | None,
    credit_level: str | None,
    tag: str | None,
) -> list[Customer]:
    stmt = _customer_stmt(
        customer_type=customer_type,
        source_channel=source_channel,
        credit_level=credit_level,
    )
    customers = list(db.scalars(stmt.order_by(Customer.id.desc())).all())
    return _filter_customers_by_terms(customers, q=q, tag=tag)


def _customer_export_items(
    db: Session,
    *,
    q: str | None,
    customer_type: str | None,
    source_channel: str | None,
    credit_level: str | None,
    tag: str | None,
) -> list[Customer]:
    stmt = _customer_stmt(
        customer_type=customer_type,
        source_channel=source_channel,
        credit_level=credit_level,
    )
    customers = list(db.scalars(stmt.order_by(Customer.id.asc())).all())
    return _filter_customers_by_terms(customers, q=q, tag=tag)


def _customer_message_items(
    db: Session,
    *,
    customer_id: int,
    limit: int = 600,
) -> list[Message]:
    messages = db.scalars(
        select(Message)
        .where(Message.customer_id == customer_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
    ).all()
    return list(messages)
