import sys
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routes.admin_geo_operation_logs import (
    _geo_route_count,
    _log_geo_point_upsert,
    _log_geo_route_calculation,
)
from app.api.routes.admin_geo_resource_reads import (
    _geo_point_items,
    _geo_route_items,
)
from app.api.routes.admin_models import (
    GeoPointRead,
    GeoPointUpsert,
    GeoRouteCalculate,
    GeoRouteRead,
)
from app.db.session import get_db
from app.models import GeoPoint, GeoRoute
from app.services.geo_service import GeoService

router = APIRouter()


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


@router.get("/geo/points", response_model=list[GeoPointRead])
def list_geo_points(
    q: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[GeoPoint]:
    return _geo_point_items(db, q=q, limit=limit)


@router.get("/geo/routes", response_model=list[GeoRouteRead])
def list_geo_routes(
    q: str | None = Query(default=None),
    source: str | None = Query(default=None),
    limit: int = Query(default=80, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[GeoRoute]:
    return _geo_route_items(db, q=q, source=source, limit=limit)


@router.post("/geo/routes/calculate", response_model=GeoRouteRead)
def calculate_geo_route(
    payload: GeoRouteCalculate, db: Session = Depends(get_db)
) -> GeoRoute:
    route = _admin_attr("GeoService", GeoService)(db).driving_route(
        payload.origin, payload.destination
    )
    if route is None:
        raise HTTPException(
            status_code=422,
            detail="无法解析起点或终点坐标，请先维护地点坐标。",
        )
    _log_geo_route_calculation(db, payload, route)
    db.commit()
    db.refresh(route)
    return route


@router.put("/geo/points", response_model=GeoPointRead)
def upsert_geo_point(payload: GeoPointUpsert, db: Session = Depends(get_db)) -> GeoPoint:
    previous_route_count = _geo_route_count(db)
    try:
        point = _admin_attr("GeoService", GeoService)(db).upsert_manual_point(
            payload.query,
            payload.longitude,
            payload.latitude,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _log_geo_point_upsert(db, payload, point, previous_route_count=previous_route_count)
    db.commit()
    db.refresh(point)
    return point
