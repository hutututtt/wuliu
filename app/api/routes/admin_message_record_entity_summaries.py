from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_message_record_value_matchers import _as_int
from app.models import Cargo, Vehicle


def _state_entity_id(
    state: dict[str, Any],
    direct_key: str,
    batch_map_key: str,
) -> int | None:
    batch_item_index = state.get("_batch_item_index")
    batch_map = state.get(batch_map_key)
    if batch_item_index and isinstance(batch_map, dict):
        mapped_id = _as_int(batch_map.get(str(batch_item_index)))
        if mapped_id:
            return mapped_id
    return _as_int(state.get(direct_key))


def _cargo_entity_summary(db: Session, state: dict[str, Any]) -> dict[str, Any]:
    cargo_id = _state_entity_id(state, "_cargo_id", "_cargo_id_by_batch_item")
    cargo = db.get(Cargo, cargo_id) if cargo_id else None
    if not cargo:
        return {}
    return {
        "entity_type": "cargo",
        "entity_id": cargo.id,
        "from_city": cargo.from_city,
        "from_address": cargo.from_address,
        "to_city": cargo.to_city,
        "to_address": cargo.to_address,
        "goods_name": cargo.goods_name,
        "weight_ton": cargo.weight_ton,
        "volume_cbm": cargo.volume_cbm,
        "truck_type": cargo.truck_type_required,
        "truck_length": cargo.truck_length_required,
        "date": cargo.load_time.isoformat() if cargo.load_time else None,
        "status": cargo.status,
    }


def _vehicle_entity_summary(db: Session, state: dict[str, Any]) -> dict[str, Any]:
    vehicle_id = _state_entity_id(state, "_vehicle_id", "_vehicle_id_by_batch_item")
    vehicle = db.get(Vehicle, vehicle_id) if vehicle_id else None
    if not vehicle:
        return {}
    return {
        "entity_type": "driver",
        "entity_id": vehicle.id,
        "plate_number": vehicle.plate_number,
        "from_city": vehicle.current_city,
        "from_address": vehicle.current_address,
        "current_city": vehicle.current_city,
        "current_address": vehicle.current_address,
        "to_city": vehicle.target_city,
        "to_address": vehicle.target_address,
        "target_city": vehicle.target_city,
        "target_address": vehicle.target_address,
        "truck_type": vehicle.truck_type,
        "truck_length": vehicle.truck_length,
        "capacity_ton": vehicle.capacity_ton,
        "date": vehicle.available_time.isoformat() if vehicle.available_time else None,
        "status": vehicle.status,
    }
