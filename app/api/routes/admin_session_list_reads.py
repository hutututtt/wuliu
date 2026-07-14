from sqlalchemy.orm import Session

from app.api.routes.admin_session_read_items import (
    _business_session_export_items,
    _business_session_list_items,
)
from app.api.routes.admin_session_reads import _session_read_rows
from app.schemas.business_session import BusinessSessionRead


def _business_session_list_rows(
    db: Session,
    *,
    status_filter: str | None,
    session_type: str | None,
    q: str | None,
    limit: int,
) -> list[BusinessSessionRead]:
    return _session_read_rows(
        db,
        _business_session_list_items(
            db,
            status_filter=status_filter,
            session_type=session_type,
            limit=limit,
        ),
        q,
    )


def _business_session_export_rows(
    db: Session,
    *,
    status_filter: str | None,
    session_type: str | None,
    q: str | None,
) -> list[BusinessSessionRead]:
    return _session_read_rows(
        db,
        _business_session_export_items(
            db,
            status_filter=status_filter,
            session_type=session_type,
        ),
        q,
    )
