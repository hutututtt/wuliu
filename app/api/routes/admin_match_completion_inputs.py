import sys
from typing import Any

from app.models import Cargo, Vehicle
from app.services.session_completion import session_completion


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _cargo_completion(cargo: Cargo) -> dict[str, Any]:
    return _admin_attr("session_completion", session_completion)(
        "cargo",
        {
            "from_city": cargo.from_city,
            "from_address": cargo.from_address,
            "to_city": cargo.to_city,
            "to_address": cargo.to_address,
            "goods_name": cargo.goods_name,
            "weight_ton": cargo.weight_ton,
            "volume_cbm": cargo.volume_cbm,
            "load_time": cargo.load_time,
        },
    )


def _vehicle_completion(vehicle: Vehicle) -> dict[str, Any]:
    return _admin_attr("session_completion", session_completion)(
        "driver",
        {
            "from_city": vehicle.current_city,
            "from_address": vehicle.current_address,
            "to_city": vehicle.target_city,
            "to_address": vehicle.target_address,
            "truck_length": vehicle.truck_length,
            "truck_type": vehicle.truck_type,
            "available_time": vehicle.available_time,
        },
    )
