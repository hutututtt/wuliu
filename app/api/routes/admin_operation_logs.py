from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.routes.admin_models import OperationLogRead
from app.api.routes.admin_operation_log_export_rows import (
    OPERATION_LOG_EXPORT_HEADERS,
    _operation_log_export_row,
)
from app.api.routes.admin_operation_log_reads import (
    _operation_log_export_items,
    _operation_log_list_items,
)
from app.api.routes.admin_utils import csv_response as _csv_response
from app.db.session import get_db
from app.models import OperationLog

router = APIRouter()


@router.get("/operation-logs", response_model=list[OperationLogRead])
def list_operation_logs(
    entity_type: str | None = Query(default=None),
    action: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=80, ge=1, le=300),
    db: Session = Depends(get_db),
) -> list[OperationLog]:
    return _operation_log_list_items(
        db,
        entity_type=entity_type,
        action=action,
        q=q,
        limit=limit,
    )


@router.get("/export/operation-logs")
def export_operation_logs(
    entity_type: str | None = Query(default=None),
    action: str | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    logs = _operation_log_export_items(db, entity_type=entity_type, action=action, q=q)
    return _csv_response(
        "operation_logs.csv",
        OPERATION_LOG_EXPORT_HEADERS,
        [_operation_log_export_row(item) for item in logs],
    )
