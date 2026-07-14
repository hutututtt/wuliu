from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.routes.admin_customer_filter_params import _customer_filter_params
from app.api.routes.admin_customer_export_queries import _customer_export_rows
from app.api.routes.admin_customer_export_rows import (
    CUSTOMER_EXPORT_HEADERS,
    _customer_export_row,
)
from app.api.routes.admin_utils import csv_response as _csv_response
from app.db.session import get_db

router = APIRouter()


@router.get("/export/customers")
def export_customers(
    q: str | None = Query(default=None),
    customer_type: str | None = Query(default=None),
    source_channel: str | None = Query(default=None),
    credit_level: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    needs_reply: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> Response:
    params = _customer_filter_params(
        q=q,
        customer_type=customer_type,
        source_channel=source_channel,
        credit_level=credit_level,
        tag=tag,
        needs_reply=needs_reply,
    )
    rows = _customer_export_rows(
        db,
        q=params.q,
        customer_type=params.customer_type,
        source_channel=params.source_channel,
        credit_level=params.credit_level,
        tag=params.tag,
        needs_reply=params.needs_reply,
    )
    return _csv_response(
        "customers.csv",
        CUSTOMER_EXPORT_HEADERS,
        [_customer_export_row(item) for item in rows],
    )
