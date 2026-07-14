from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_message_record_entity_summaries import (
    _cargo_entity_summary,
    _vehicle_entity_summary,
)
from app.models import BusinessSession


def _entity_summary(db: Session, session: BusinessSession | None) -> dict[str, Any]:
    if not session:
        return {}
    state = session.state or {}
    if session.session_type == "cargo":
        return _cargo_entity_summary(db, state)
    return _vehicle_entity_summary(db, state)
