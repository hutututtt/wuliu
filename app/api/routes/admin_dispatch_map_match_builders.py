from sqlalchemy.orm import Session

from app.api.routes.admin_constants import ACTIVE_CARGO_STATUSES
from app.api.routes.admin_dispatch_map_entity_builders import (
    _build_cargo_dispatch_map,
    _build_driver_dispatch_map,
)
from app.api.routes.admin_dispatch_map_points import (
    _cargo_pickup_point,
    _vehicle_current_point,
)
from app.api.routes.admin_dispatch_map_presenters import _dispatch_match_line
from app.api.routes.admin_dispatch_map_queries import _active_dispatch_match_stmt
from app.api.routes.admin_models import DispatchMapLine, DispatchMapPoint
from app.models import Cargo, MatchRecord, Vehicle
from app.services.geo_service import GeoService


def _dispatch_match_vehicle_ready(match: MatchRecord, vehicle: Vehicle | None) -> bool:
    if vehicle is None:
        return False
    if match.status == "confirmed":
        return vehicle.status in {"available", "on_trip"}
    return vehicle.status == "available"


def _build_match_dispatch_map(
    db: Session,
    geo: GeoService,
    warnings: list[str],
) -> tuple[dict[str, DispatchMapPoint], list[DispatchMapLine]]:
    points_by_id = _build_cargo_dispatch_map(db, geo, warnings)
    points_by_id.update(_build_driver_dispatch_map(db, geo, warnings))
    lines: list[DispatchMapLine] = []

    for match in db.scalars(_active_dispatch_match_stmt()).all():
        cargo = db.get(Cargo, match.cargo_id)
        vehicle = db.get(Vehicle, match.vehicle_id)
        driver = vehicle.driver if vehicle else None
        if cargo is None or driver is None:
            continue
        if cargo.status not in ACTIVE_CARGO_STATUSES:
            continue
        if not _dispatch_match_vehicle_ready(match, vehicle):
            continue

        pickup_point = _cargo_pickup_point(db, geo, cargo, warnings, matched=True)
        if pickup_point:
            points_by_id[pickup_point.id] = pickup_point

        driver_point = _vehicle_current_point(
            db,
            geo,
            vehicle,
            driver,
            warnings,
            matched=True,
        )
        if driver_point:
            points_by_id[driver_point.id] = driver_point
        if not driver_point or not pickup_point:
            continue

        lines.append(_dispatch_match_line(match, cargo, driver, driver_point, pickup_point))
    return points_by_id, lines
