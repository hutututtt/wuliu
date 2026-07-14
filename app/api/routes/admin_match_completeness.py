import sys
from typing import Any

from app.api.routes.admin_match_completion_inputs import (
    _cargo_completion,
    _vehicle_completion,
)
from app.api.routes.admin_match_completion_payloads import _match_completion_payload
from app.models import Cargo, MatchRecord, Vehicle


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_business_completeness(match: MatchRecord) -> dict[str, Any]:
    cargo = match.cargo
    vehicle = match.vehicle
    if cargo is None or vehicle is None:
        return {
            "cargo": {"completion_percent": 0, "is_complete": False, "missing_fields": []},
            "vehicle": {"completion_percent": 0, "is_complete": False, "missing_fields": []},
            "ready_for_notice": False,
            "blocking_reasons": ["货源或车源不存在"],
        }
    return _admin_attr(
        "_current_match_business_completeness",
        _current_match_business_completeness,
    )(cargo, vehicle)


def _current_match_business_completeness(cargo: Cargo, vehicle: Vehicle) -> dict[str, Any]:
    return _match_completion_payload(
        _cargo_completion(cargo),
        _vehicle_completion(vehicle),
    )
