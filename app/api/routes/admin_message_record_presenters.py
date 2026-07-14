from typing import Any

from app.api.routes.admin_message_record_detail_fields import (
    _business_record_detail_fields,
)
from app.api.routes.admin_message_record_status_fields import _status_business_record_details
from app.api.routes.admin_message_record_values import _parsed_value, _record_route_fields
from app.models import BusinessSession


def _business_record_from_parsed(
    classification: str,
    record: dict[str, Any] | None,
    *,
    session: BusinessSession | None = None,
    entity: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    merged = {**(entity or {}), **(record or {})}
    merged.update(_manual_entity_overrides(session, entity))
    route_from, route_to, route = _record_route_fields(merged)
    plate, goods, reason, _truck_type, _truck_length, _weight, details = (
        _business_record_detail_fields(
            merged,
            route=route,
            route_from=route_from,
            route_to=route_to,
        )
    )
    primary = route or plate or goods or reason
    normalized_class = str(classification or "")
    if normalized_class in {"cargo", "driver"}:
        if not primary and not details:
            return None
    elif normalized_class in {"update", "confirm", "reject", "cancel", "complete"}:
        details = _status_business_record_details(merged, details, normalized_class)
        primary = primary or reason or route or normalized_class
    else:
        return None
    return {
        "type": normalized_class,
        "entity_type": (entity or {}).get("entity_type")
        or ("driver" if normalized_class == "driver" else "cargo" if normalized_class == "cargo" else None),
        "entity_id": (entity or {}).get("entity_id"),
        "session_id": session.id if session else None,
        "session_type": session.session_type if session else None,
        "primary": primary,
        "from": route_from,
        "to": route_to,
        "details": details,
    }


def _manual_entity_overrides(
    session: BusinessSession | None,
    entity: dict[str, Any] | None,
) -> dict[str, Any]:
    if not session or not entity:
        return {}
    manual_fields = session.state.get("_manual_edited_fields") if session.state else None
    if not isinstance(manual_fields, list):
        return {}
    return {
        field: entity[field]
        for field in manual_fields
        if isinstance(field, str) and field in entity
    }
