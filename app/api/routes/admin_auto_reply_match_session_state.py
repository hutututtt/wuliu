from app.models import Cargo, Vehicle


def _match_missing_reply_cargo_session_state(cargo: Cargo) -> dict[str, object]:
    return {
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
        "_cargo_id": cargo.id,
        "_cargo_ids": [cargo.id],
    }


def _match_missing_reply_driver_session_state(vehicle: Vehicle) -> dict[str, object]:
    return {
        "from_city": vehicle.current_city,
        "from_address": vehicle.current_address,
        "to_city": vehicle.target_city,
        "to_address": vehicle.target_address,
        "truck_type": vehicle.truck_type,
        "truck_length": vehicle.truck_length,
        "weight_ton": vehicle.capacity_ton,
        "plate_number": vehicle.plate_number,
        "date": vehicle.available_time.isoformat() if vehicle.available_time else None,
        "_vehicle_id": vehicle.id,
        "_vehicle_ids": [vehicle.id],
    }
