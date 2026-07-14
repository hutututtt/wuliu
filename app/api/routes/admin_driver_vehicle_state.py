from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Driver, Vehicle

DRIVER_PAYLOAD_FIELDS = {"customer_id", "driver_name", "phone", "remark"}
VEHICLE_PAYLOAD_FIELDS = {
    "status",
    "plate_number",
    "truck_type",
    "truck_length",
    "capacity_ton",
    "current_city",
    "current_address",
    "target_city",
    "target_address",
    "available_time",
}


def _split_driver_payload(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    driver_data = {key: value for key, value in data.items() if key in DRIVER_PAYLOAD_FIELDS}
    vehicle_data = {key: value for key, value in data.items() if key in VEHICLE_PAYLOAD_FIELDS}
    return driver_data, vehicle_data


def _latest_vehicle_for_driver(
    db: Session, driver: Driver, *, create: bool = False
) -> Vehicle | None:
    vehicle = db.scalar(
        select(Vehicle)
        .where(Vehicle.driver_id == driver.id)
        .order_by(Vehicle.updated_at.desc(), Vehicle.id.desc())
        .limit(1)
    )
    if vehicle is None and create:
        vehicle = Vehicle(driver_id=driver.id, status="available")
        db.add(vehicle)
        db.flush()
    return vehicle
