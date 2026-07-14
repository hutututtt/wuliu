from sqlalchemy.orm import Session

from app.api.routes.admin_dispatch_map_point_base import (
    _dispatch_map_point_from_geo,
    _location_text,
)
from app.api.routes.admin_models import DispatchMapPoint
from app.models import Customer, Driver, Vehicle
from app.services.geo_service import GeoService


def _vehicle_current_point(
    db: Session,
    geo: GeoService,
    vehicle: Vehicle,
    driver: Driver,
    warnings: list[str],
    *,
    matched: bool = False,
) -> DispatchMapPoint | None:
    customer = db.get(Customer, driver.customer_id) if driver.customer_id else None
    current_location = _location_text(vehicle.current_city, vehicle.current_address)
    title = driver.driver_name or vehicle.plate_number or f"司机 #{driver.id}"
    subtitle = " / ".join(
        [
            item
            for item in [
                vehicle.plate_number,
                vehicle.truck_length,
                vehicle.truck_type,
                f"去 {vehicle.target_city}" if vehicle.target_city else None,
            ]
            if item
        ]
    )
    point = _dispatch_map_point_from_geo(
        point_id=f"vehicle:{vehicle.id}:current",
        role="driver_current",
        entity_type="vehicle",
        entity_id=vehicle.id,
        customer=customer,
        title=title,
        subtitle=subtitle or None,
        location=current_location,
        geo_point=geo.geocode(current_location, allow_remote=True),
        status_value=vehicle.status,
        updated_at=vehicle.updated_at,
        meta={
            "driver_id": driver.id,
            "vehicle_id": vehicle.id,
            "matched": matched,
            "plate_number": vehicle.plate_number,
            "truck_length": vehicle.truck_length,
            "truck_type": vehicle.truck_type,
            "capacity_ton": (
                float(vehicle.capacity_ton) if vehicle.capacity_ton is not None else None
            ),
            "available_time": (
                vehicle.available_time.isoformat() if vehicle.available_time else None
            ),
            "target_city": vehicle.target_city,
        },
    )
    if not point and current_location:
        warnings.append(f"车辆 #{vehicle.id} 当前位置未解析：{current_location}")
    return point
