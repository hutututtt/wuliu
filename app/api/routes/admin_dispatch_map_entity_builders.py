from sqlalchemy.orm import Session

from app.api.routes.admin_dispatch_map_points import (
    _cargo_pickup_point,
    _vehicle_current_point,
)
from app.api.routes.admin_dispatch_map_queries import (
    _active_cargo_stmt,
    _active_vehicle_stmt,
)
from app.api.routes.admin_models import DispatchMapPoint
from app.services.geo_service import GeoService


def _build_cargo_dispatch_map(
    db: Session,
    geo: GeoService,
    warnings: list[str],
) -> dict[str, DispatchMapPoint]:
    points_by_id: dict[str, DispatchMapPoint] = {}
    for cargo in db.scalars(_active_cargo_stmt()).all():
        pickup_point = _cargo_pickup_point(db, geo, cargo, warnings)
        if pickup_point:
            points_by_id[pickup_point.id] = pickup_point
    return points_by_id


def _build_driver_dispatch_map(
    db: Session,
    geo: GeoService,
    warnings: list[str],
) -> dict[str, DispatchMapPoint]:
    points_by_id: dict[str, DispatchMapPoint] = {}
    for vehicle in db.scalars(_active_vehicle_stmt()).all():
        driver = vehicle.driver
        if not driver:
            continue
        driver_point = _vehicle_current_point(db, geo, vehicle, driver, warnings)
        if driver_point:
            points_by_id[driver_point.id] = driver_point
    return points_by_id
