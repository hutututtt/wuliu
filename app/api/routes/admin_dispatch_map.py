from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes.admin_dispatch_map_builders import (
    _build_cargo_dispatch_map,
    _build_dispatch_map,
    _build_driver_dispatch_map,
    _build_match_dispatch_map,
    _dispatch_match_vehicle_ready,
)
from app.api.routes.admin_dispatch_map_points import (
    _cargo_pickup_point,
    _dispatch_map_point_from_geo,
    _driver_current_point,
    _location_text,
    _vehicle_current_point,
)
from app.api.routes.admin_dispatch_map_presenters import (
    _dispatch_line_tone,
    _dispatch_map_response,
    _dispatch_match_line,
    _point_coordinate,
)
from app.api.routes.admin_dispatch_map_queries import (
    _active_cargo_stmt,
    _active_dispatch_match_stmt,
    _active_driver_stmt,
    _active_vehicle_stmt,
)
from app.api.routes.admin_models import DispatchMapRead
from app.db.session import get_db

router = APIRouter()


@router.get("/dispatch-map", response_model=DispatchMapRead)
def get_dispatch_map(
    mode: str = Query(default="matches", pattern="^(matches|cargo|drivers)$"),
    db: Session = Depends(get_db),
) -> DispatchMapRead:
    return _build_dispatch_map(db, mode=mode)
