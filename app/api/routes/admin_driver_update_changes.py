from app.api.routes.admin_utils import change_set as _change_set
from app.models import Driver, Vehicle


def _driver_update_changes(
    driver: Driver,
    vehicle: Vehicle | None,
    *,
    driver_data: dict,
    vehicle_data: dict,
) -> dict[str, dict[str, object]]:
    driver_changes = _change_set(driver, driver_data)
    vehicle_changes = _change_set(vehicle, vehicle_data) if vehicle and vehicle_data else {}
    changes = {}
    if driver_changes:
        changes["driver"] = driver_changes
    if vehicle_changes:
        changes["vehicle"] = vehicle_changes
    return changes
