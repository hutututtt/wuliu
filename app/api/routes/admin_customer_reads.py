from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routes.admin_customer_filter_params import _customer_list_params
from app.api.routes.admin_customer_list_results import (
    _customer_list_rows,
    _customer_message_rows,
)
from app.api.routes.admin_customer_read_items import (
    _customer_list_items,
    _customer_message_items,
)
from app.api.routes.admin_readers import customer_read as _customer_read
from app.db.session import get_db
from app.models import Customer
from app.schemas.customer import CustomerRead
from app.schemas.message import MessageRead

router = APIRouter()


@router.get("/customers", response_model=list[CustomerRead])
def list_customers(
    q: str | None = Query(default=None),
    customer_type: str | None = Query(default=None),
    source_channel: str | None = Query(default=None),
    credit_level: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    needs_reply: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[CustomerRead]:
    params = _customer_list_params(
        q=q,
        customer_type=customer_type,
        source_channel=source_channel,
        credit_level=credit_level,
        tag=tag,
        needs_reply=needs_reply,
        limit=limit,
        offset=offset,
    )
    customers = _customer_list_items(
        db,
        q=params.q,
        customer_type=params.customer_type,
        source_channel=params.source_channel,
        credit_level=params.credit_level,
        tag=params.tag,
    )
    return _customer_list_rows(
        db,
        customers,
        needs_reply=params.needs_reply,
        limit=params.limit,
        offset=params.offset,
    )


@router.get("/customers/{customer_id}", response_model=CustomerRead)
def get_customer(customer_id: int, db: Session = Depends(get_db)) -> CustomerRead:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return _customer_read(db, customer)


@router.get("/customers/{customer_id}/messages", response_model=list[MessageRead])
def list_customer_messages(customer_id: int, db: Session = Depends(get_db)) -> list[MessageRead]:
    return _customer_message_rows(db, _customer_message_items(db, customer_id=customer_id))
