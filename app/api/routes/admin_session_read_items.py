from sqlalchemy.orm import Session

from app.api.routes.admin_session_reads import _business_session_stmt
from app.models import BusinessSession


def _business_session_list_items(
    db: Session,
    *,
    status_filter: str | None,
    session_type: str | None,
    limit: int,
) -> list[BusinessSession]:
    stmt = _business_session_stmt(status_filter=status_filter, session_type=session_type)
    sessions = db.scalars(stmt.order_by(BusinessSession.updated_at.desc()).limit(limit)).all()
    return list(sessions)


def _business_session_export_items(
    db: Session,
    *,
    status_filter: str | None,
    session_type: str | None,
) -> list[BusinessSession]:
    stmt = _business_session_stmt(status_filter=status_filter, session_type=session_type)
    sessions = db.scalars(stmt.order_by(BusinessSession.id.asc())).all()
    return list(sessions)
