from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.routes.admin_message_export_queries import _message_export_items
from app.api.routes.admin_message_export_rows import (
    MESSAGE_EXPORT_HEADERS,
    _message_export_row,
)
from app.api.routes.admin_utils import csv_response as _csv_response
from app.db.session import get_db

router = APIRouter()


@router.get("/export/messages")
def export_messages(
    q: str | None = Query(default=None),
    customer_id: int | None = Query(default=None),
    classification: str | None = Query(default=None),
    training_label: str | None = Query(default=None),
    reply_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> Response:
    messages, customers = _message_export_items(
        db,
        q=q,
        customer_id=customer_id,
        classification=classification,
        training_label=training_label,
        reply_only=reply_only,
    )
    return _csv_response(
        "messages.csv",
        MESSAGE_EXPORT_HEADERS,
        [_message_export_row(item, customers) for item in messages],
    )
