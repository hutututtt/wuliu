from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.routes.admin_followup_export_rows import (
    FOLLOW_UP_EXPORT_HEADERS,
    _follow_up_export_row,
)
from app.api.routes.admin_followup_read_results import _follow_up_export_read_rows
from app.api.routes.admin_utils import csv_response as _csv_response
from app.db.session import get_db

router = APIRouter()


@router.get("/export/follow-ups")
def export_follow_ups(
    status_filter: str | None = Query(default=None, alias="status"),
    customer_id: int | None = Query(default=None),
    follow_type: str | None = Query(default=None),
    due: str | None = Query(default=None, pattern="^(overdue|scheduled|unscheduled)$"),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    rows = _follow_up_export_read_rows(
        db,
        status_filter=status_filter,
        customer_id=customer_id,
        follow_type=follow_type,
        due=due,
        q=q,
    )
    return _csv_response(
        "follow_ups.csv",
        FOLLOW_UP_EXPORT_HEADERS,
        [_follow_up_export_row(item) for item in rows],
    )
