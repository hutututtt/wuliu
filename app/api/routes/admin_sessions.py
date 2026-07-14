from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.routes.admin_session_list_reads import (
    _business_session_export_rows,
    _business_session_list_rows,
)
from app.api.routes.admin_session_reads import (
    _business_session_stmt,
    _filter_session_reads,
    _session_read,
    _session_read_rows,
)
from app.api.routes.admin_session_export_rows import SESSION_EXPORT_HEADERS, _session_export_row
from app.api.routes.admin_utils import (
    csv_response as _csv_response,
)
from app.db.session import get_db
from app.schemas.business_session import BusinessSessionRead

router = APIRouter()


@router.get("/sessions", response_model=list[BusinessSessionRead])
def list_business_sessions(
    status_filter: str | None = Query(default=None, alias="status"),
    session_type: str | None = Query(default=None),
    q: str | None = None,
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[BusinessSessionRead]:
    return _business_session_list_rows(
        db,
        status_filter=status_filter,
        session_type=session_type,
        q=q,
        limit=limit,
    )


@router.get("/export/sessions")
def export_sessions(
    status_filter: str | None = Query(default=None, alias="status"),
    session_type: str | None = Query(default=None),
    q: str | None = None,
    db: Session = Depends(get_db),
) -> Response:
    rows = _business_session_export_rows(
        db,
        status_filter=status_filter,
        session_type=session_type,
        q=q,
    )
    return _csv_response(
        "sessions.csv",
        SESSION_EXPORT_HEADERS,
        [_session_export_row(item) for item in rows],
    )
