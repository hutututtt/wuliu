from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes.admin_geo import _sync_geo_locations
from app.api.routes.admin_missing_geo_reads import _missing_match_geo_locations
from app.api.routes.admin_models import GeoSyncResult, MissingGeoLocationRead
from app.db.session import get_db

router = APIRouter()


@router.get("/geo/missing-match-locations", response_model=list[MissingGeoLocationRead])
def list_missing_match_geo_locations(
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
) -> list[MissingGeoLocationRead]:
    return _missing_match_geo_locations(db, limit)


@router.post("/geo/missing-match-locations/sync", response_model=GeoSyncResult)
def sync_missing_match_geo_locations(db: Session = Depends(get_db)) -> dict[str, int]:
    locations = [
        item.location
        for item in _missing_match_geo_locations(db, limit=300)
        if not item.resolved
    ]
    return _sync_geo_locations(
        db,
        locations,
        summary_prefix="同步影响匹配的待补坐标",
    )
