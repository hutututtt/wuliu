from sqlalchemy import func, or_

from app.api.routes.admin_message_record_update_scores import (
    _message_update_number_score,
    _message_update_text_score,
)
from app.api.routes.admin_message_record_value_matchers import (
    _as_float,
    _as_int,
    _normalize_text,
    _number_matches_state,
    _parsed_matches_state,
)
from app.models import BusinessSession, Message


def _session_belongs_to_message(message_id: int):
    return or_(
        BusinessSession.last_message_id == message_id,
        func.json_extract(BusinessSession.state, "$._generated_by_message_id")
        == message_id,
    )


def _session_references_message(session: BusinessSession, message_id: int) -> bool:
    state = session.state or {}
    raw_ids = state.get("_updated_by_message_ids")
    if isinstance(raw_ids, list):
        return str(message_id) in {str(raw_id) for raw_id in raw_ids}
    return False


def _session_matches_update_message(session: BusinessSession, message: Message) -> bool:
    parsed = message.parsed_result or {}
    if not isinstance(parsed, dict) or not parsed:
        return False
    state = session.state or {}
    if not state:
        return False
    score, strong_score = _message_update_text_score(parsed, state)
    number_score, number_strong_score = _message_update_number_score(parsed, state)
    score += number_score
    strong_score += number_strong_score
    return score >= 3 or (score >= 2 and strong_score >= 1)
