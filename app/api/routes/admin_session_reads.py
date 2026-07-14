from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_session_read_payloads import _session_read_payload
from app.api.routes.admin_session_search_text import _session_search_text
from app.api.routes.admin_utils import search_terms as _search_terms
from app.models import BusinessSession
from app.schemas.business_session import BusinessSessionRead


def _business_session_stmt(
    *,
    status_filter: str | None = None,
    session_type: str | None = None,
):
    stmt = select(BusinessSession)
    if status_filter:
        stmt = stmt.where(BusinessSession.status == status_filter)
    if session_type:
        stmt = stmt.where(BusinessSession.session_type == session_type)
    return stmt


def _session_read(db: Session, session: BusinessSession) -> BusinessSessionRead:
    return BusinessSessionRead.model_validate(_session_read_payload(db, session))


def _filter_session_reads(
    sessions: list[BusinessSessionRead], q: str | None
) -> list[BusinessSessionRead]:
    terms = _search_terms(q)
    if not terms:
        return sessions
    return [item for item in sessions if all(term in _session_search_text(item) for term in terms)]


def _session_read_rows(
    db: Session,
    sessions: list[BusinessSession],
    q: str | None,
) -> list[BusinessSessionRead]:
    return _filter_session_reads([_session_read(db, session) for session in sessions], q)
