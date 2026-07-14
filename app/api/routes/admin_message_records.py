from app.api.routes.admin_message_record_batch_sessions import _batch_sessions_by_index
from app.api.routes.admin_message_record_cards import business_records_for_message
from app.api.routes.admin_message_record_entities import _entity_summary
from app.api.routes.admin_message_record_presenters import (
    _business_record_from_parsed,
    _parsed_value,
)
from app.api.routes.admin_message_record_session_selection import _latest_message_bound_session
from app.api.routes.admin_message_record_sessions import (
    _as_float,
    _as_int,
    _message_bound_session,
    _message_bound_sessions,
    _normalize_text,
    _number_matches_state,
    _parsed_matches_state,
    _session_belongs_to_message,
    _session_matches_update_message,
    _session_references_message,
)
from app.api.routes.admin_message_visibility import _message_hidden_from_list
from app.models import Message


def visible_message_items(messages: list[Message]) -> list[Message]:
    seen_auto_replies: set[tuple[int | None, str]] = set()
    visible: list[Message] = []
    for message in messages:
        if _message_hidden_from_list(message):
            continue
        if message.classification == "auto_reply":
            key = (message.customer_id, message.content or "")
            if key in seen_auto_replies:
                continue
            seen_auto_replies.add(key)
        visible.append(message)
    return visible
