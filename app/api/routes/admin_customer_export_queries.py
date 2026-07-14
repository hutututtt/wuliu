from sqlalchemy.orm import Session

from app.api.routes.admin_customer_list_results import (
    _customer_read_rows,
    _filter_customer_rows_by_reply,
)
from app.api.routes.admin_customer_read_items import _customer_export_items
from app.schemas.customer import CustomerRead


def _customer_export_rows(
    db: Session,
    *,
    q: str | None,
    customer_type: str | None,
    source_channel: str | None,
    credit_level: str | None,
    tag: str | None,
    needs_reply: bool,
) -> list[CustomerRead]:
    customers = _customer_export_items(
        db,
        q=q,
        customer_type=customer_type,
        source_channel=source_channel,
        credit_level=credit_level,
        tag=tag,
    )
    return _filter_customer_rows_by_reply(
        _customer_read_rows(db, customers),
        needs_reply=needs_reply,
    )
