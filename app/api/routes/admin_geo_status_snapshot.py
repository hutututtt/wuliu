from sqlalchemy.orm import Session

from app.api.routes.admin_geo_cache_counts import _geo_cache_counts
from app.api.routes.admin_geo_cached_points import _cached_geo_points_by_query
from app.api.routes.admin_geo_location_reads import (
    _business_locations,
    _offline_point_for_normalized,
)
from app.api.routes.admin_geo_status_payloads import _geo_status_payload
from app.api.routes.admin_matching_strategy import _map_provider_plan
from app.services.geo_service import GeoService


def _geo_status_snapshot(db: Session) -> dict:
    locations = _business_locations(db)
    cached_points_by_query = _cached_geo_points_by_query(db)
    unresolved: list[str] = []
    resolved = 0
    for location in locations:
        normalized = GeoService.normalize(location)
        if normalized and (
            normalized in cached_points_by_query
            or _offline_point_for_normalized(normalized)
        ):
            resolved += 1
        else:
            unresolved.append(location)
    cached_points, cached_routes = _geo_cache_counts(db)
    return _geo_status_payload(
        provider_plan=_map_provider_plan(),
        cached_points=cached_points,
        cached_routes=cached_routes,
        locations=locations,
        resolved=resolved,
        unresolved=unresolved,
    )
