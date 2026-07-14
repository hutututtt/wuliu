from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_geo_cache_counts import _geo_cache_counts
from app.api.routes.admin_geo_location_reads import (
    _business_locations,
    _offline_point_for_normalized,
)
from app.api.routes.admin_geo_status_snapshot import (
    _geo_status_payload,
    _geo_status_snapshot,
)
from app.api.routes.admin_geo_status_resolution import _geo_resolution_counts
from app.api.routes.admin_geo_sync import _sync_geo_locations
from app.api.routes.admin_matching_strategy import _map_provider_plan
from app.api.routes.admin_models import GeoSyncResult
from app.db.session import get_db

router = APIRouter()


@router.get("/geo/status")
def get_geo_status(db: Session = Depends(get_db)) -> dict:
    locations = _business_locations(db)
    resolved, unresolved = _geo_resolution_counts(db, locations)
    cached_points, cached_routes = _geo_cache_counts(db)
    return _geo_status_payload(
        provider_plan=_map_provider_plan(),
        cached_points=cached_points,
        cached_routes=cached_routes,
        locations=locations,
        resolved=resolved,
        unresolved=unresolved,
    )


@router.post("/geo/sync", response_model=GeoSyncResult)
def sync_geo_points(db: Session = Depends(get_db)) -> dict[str, int]:
    return _sync_geo_locations(
        db,
        _business_locations(db),
        summary_prefix="同步业务地点坐标",
    )
