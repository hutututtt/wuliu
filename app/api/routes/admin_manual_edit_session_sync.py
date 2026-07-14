from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_manual_edit_session_fields import CARGO_MANUAL_FIELD_MAP, DRIVER_MANUAL_FIELD_MAP
from app.models import BusinessSession


def sync_manual_cargo_session_state(db: Session, cargo_id: int, changes: dict[str, Any]) -> None:
    _sync_manual_session_state(
        db, "cargo", ("_cargo_id", "_cargo_ids", "_cargo_id_by_batch_item"),
        cargo_id, changes, CARGO_MANUAL_FIELD_MAP,
    )


def sync_manual_driver_session_state(
    db: Session, vehicle_id: int | None, changes: dict[str, Any]
) -> None:
    if vehicle_id is None:
        return
    _sync_manual_session_state(
        db, "driver", ("_vehicle_id", "_vehicle_ids", "_vehicle_id_by_batch_item"),
        vehicle_id, changes, DRIVER_MANUAL_FIELD_MAP,
    )


def _sync_manual_session_state(
    db: Session,
    session_type: str,
    entity_keys: tuple[str, str, str],
    entity_id: int,
    changes: dict[str, Any],
    field_map: dict[str, list[str]],
) -> None:
    state_updates = _session_state_updates(changes, field_map)
    if not state_updates:
        return
    sessions = db.scalars(
        select(BusinessSession).where(BusinessSession.session_type == session_type)
    ).all()
    for session in sessions:
        state = dict(session.state or {})
        if entity_id not in _state_entity_ids(state, entity_keys):
            continue
        manual_fields = set(state.get("_manual_edited_fields") or [])
        manual_fields.update(state_updates)
        state.update(state_updates)
        state["_manual_edited_fields"] = sorted(manual_fields)
        session.state = state


def _session_state_updates(
    changes: dict[str, Any],
    field_map: dict[str, list[str]],
) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    for source, value in changes.items():
        if source not in field_map:
            continue
        for target in field_map[source]:
            updates[target] = _json_value(value)
    return updates


def _state_entity_ids(state: dict[str, Any], entity_keys: tuple[str, str, str]) -> set[int]:
    direct_key, ids_key, batch_key = entity_keys
    raw_ids = [state.get(direct_key), *(state.get(ids_key) or [])]
    batch_map = state.get(batch_key)
    if isinstance(batch_map, dict):
        raw_ids.extend(batch_map.values())
    ids: set[int] = set()
    for raw_id in raw_ids:
        try:
            ids.add(int(raw_id))
        except (TypeError, ValueError):
            continue
    return ids


def _json_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    return value
