from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_message_record_session_matchers import (
    _as_float,
    _as_int,
    _normalize_text,
    _number_matches_state,
    _parsed_matches_state,
    _session_belongs_to_message,
    _session_matches_update_message,
    _session_references_message,
)
from app.api.routes.admin_message_record_session_selection import (
    _latest_message_bound_session,
)
from app.models import BusinessSession, Message


def _message_bound_session(db: Session, message: Message) -> BusinessSession | None:
    return _latest_message_bound_session(_message_bound_sessions(db, message))


def _message_bound_sessions(db: Session, message: Message) -> list[BusinessSession]:
    if not message.customer_id:
        return []
    direct_sessions = list(
        db.scalars(
            select(BusinessSession)
            .where(
                BusinessSession.customer_id == message.customer_id,
                _session_belongs_to_message(message.id),
            )
            .order_by(BusinessSession.id.asc())
        ).all()
    )
    sessions_by_id = {session.id: session for session in direct_sessions}
    if str(message.classification or "") == "update":
        candidates = db.scalars(
            select(BusinessSession)
            .where(BusinessSession.customer_id == message.customer_id)
            .order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
            .limit(20)
        ).all()
        for session in candidates:
            if session.id in sessions_by_id:
                continue
            if _session_references_message(session, message.id) or _session_matches_update_message(
                session,
                message,
            ):
                sessions_by_id[session.id] = session
    return sorted(sessions_by_id.values(), key=lambda session: session.id)
