from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.admin_geo_operation_logs import _geo_sync_changes, _geo_sync_summary
from app.api.routes.admin_geo_sync_selection import _unique_location_texts
from app.api.routes.admin_utils import log_operation as _log_operation
from app.models import GeoRoute
from app.services.geo_service import GeoService
from app.services.matching_service import MatchingService


def _sync_geo_locations(
    db: Session, locations: list[str], *, summary_prefix: str
) -> dict[str, int]:
    geo = GeoService(db)
    resolved = 0
    unresolved = 0
    unique_locations = _unique_location_texts(locations)
    for location in unique_locations:
        if geo.geocode(location, allow_remote=True):
            resolved += 1
        else:
            unresolved += 1
    match_result = MatchingService(db).match_all()
    _log_operation(
        db,
        action="sync",
        entity_type="geo_point",
        entity_id=None,
        summary=_geo_sync_summary(
            summary_prefix=summary_prefix,
            resolved=resolved,
            unresolved=unresolved,
        ),
        changes=_geo_sync_changes(
            attempted=len(unique_locations),
            resolved=resolved,
            unresolved=unresolved,
            created_matches=match_result["created"],
            updated_matches=match_result["updated"],
        ),
    )
    db.commit()
    return {
        "attempted": len(unique_locations),
        "resolved": resolved,
        "unresolved": unresolved,
        "routes_cached": db.scalar(select(func.count()).select_from(GeoRoute)) or 0,
        "created_matches": match_result["created"],
        "updated_matches": match_result["updated"],
    }
