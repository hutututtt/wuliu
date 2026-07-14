from sqlalchemy.orm import Session

from app.api.routes.admin_message_record_sessions import _message_bound_sessions
from app.models import BusinessSession, Message


def _batch_sessions_by_index(db: Session, message: Message) -> dict[str, BusinessSession]:
    sessions_by_index: dict[str, BusinessSession] = {}
    for bound_session in _message_bound_sessions(db, message):
        state = bound_session.state or {}
        index = state.get("_batch_item_index")
        if index is not None:
            sessions_by_index[str(index)] = bound_session
    return sessions_by_index
