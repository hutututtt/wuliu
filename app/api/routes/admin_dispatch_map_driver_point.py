from sqlalchemy.orm import Session

from app.api.routes.admin_dispatch_map_point_base import (
    _dispatch_map_point_from_geo,
    _location_text,
)
from app.api.routes.admin_models import DispatchMapPoint
from app.models import Customer, Driver
from app.services.geo_service import GeoService


def _driver_current_point(
    db: Session,
    geo: GeoService,
    driver: Driver,
    warnings: list[str],
    *,
    matched: bool = False,
) -> DispatchMapPoint | None:
    customer = db.get(Customer, driver.customer_id) if driver.customer_id else None
    current_location = _location_text(driver.current_city, driver.current_address)
    title = driver.driver_name or driver.plate_number or f"司机 #{driver.id}"
    subtitle = " / ".join(
        [
            item
            for item in [
                driver.plate_number,
                driver.truck_length,
                driver.truck_type,
                f"去 {driver.target_city}" if driver.target_city else None,
            ]
            if item
        ]
    )
    point = _dispatch_map_point_from_geo(
        point_id=f"driver:{driver.id}:current",
        role="driver_current",
        entity_type="driver",
        entity_id=driver.id,
        customer=customer,
        title=title,
        subtitle=subtitle or None,
        location=current_location,
        geo_point=geo.geocode(current_location, allow_remote=True),
        status_value=driver.status,
        updated_at=driver.updated_at,
        meta={
            "driver_id": driver.id,
            "matched": matched,
            "plate_number": driver.plate_number,
            "truck_length": driver.truck_length,
            "truck_type": driver.truck_type,
            "capacity_ton": (
                float(driver.capacity_ton) if driver.capacity_ton is not None else None
            ),
            "available_time": (
                driver.available_time.isoformat() if driver.available_time else None
            ),
            "target_city": driver.target_city,
        },
    )
    if not point and current_location:
        warnings.append(f"司机 #{driver.id} 当前位置未解析：{current_location}")
    return point
