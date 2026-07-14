from sqlalchemy.orm import Session

from app.api.routes.admin_dispatch_map_entity_builders import (
    _build_cargo_dispatch_map,
    _build_driver_dispatch_map,
)
from app.api.routes.admin_dispatch_map_match_builders import (
    _build_match_dispatch_map,
    _dispatch_match_vehicle_ready,
)
from app.api.routes.admin_dispatch_map_presenters import _dispatch_map_response
from app.api.routes.admin_models import DispatchMapRead
from app.services.geo_service import GeoService


def _build_dispatch_map(db: Session, mode: str = "matches") -> DispatchMapRead:
    geo = GeoService(db)
    warnings: list[str] = []

    if mode == "cargo":
        return _dispatch_map_response(
            mode=mode,
            points_by_id=_build_cargo_dispatch_map(db, geo, warnings),
            lines=[],
            warnings=warnings,
        )

    if mode == "drivers":
        return _dispatch_map_response(
            mode=mode,
            points_by_id=_build_driver_dispatch_map(db, geo, warnings),
            lines=[],
            warnings=warnings,
        )

    points_by_id, lines = _build_match_dispatch_map(db, geo, warnings)
    return _dispatch_map_response(
        mode=mode,
        points_by_id=points_by_id,
        lines=lines,
        warnings=warnings,
    )
