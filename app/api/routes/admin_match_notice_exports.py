from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.routes.admin_match_export_utils import _admin_attr, _query_value
from app.api.routes.admin_match_notice_export_rows import (
    MATCH_NOTICE_EXPORT_HEADERS,
    _match_notice_export_row,
)
from app.api.routes.admin_utils import csv_response as _csv_response
from app.db.session import get_db

router = APIRouter()


@router.get("/export/match-notices")
def export_match_notices(
    status_filter: str | None = Query(default=None, alias="status"),
    target: str | None = Query(default=None, pattern="^(cargo|driver)$"),
    db: Session = Depends(get_db),
) -> Response:
    status_filter = _query_value(status_filter)
    target = _query_value(target)
    rows = _admin_attr("list_match_notices", lambda **_kwargs: [])(
        status_filter=status_filter,
        target=target,
        limit=1000,
        db=db,
    )
    return _csv_response(
        "match_notices.csv",
        MATCH_NOTICE_EXPORT_HEADERS,
        [_match_notice_export_row(item) for item in rows],
    )
