from app.api.routes.admin_models import GeoPointUpsert, GeoRouteCalculate
from app.models import GeoPoint, GeoRoute


def _geo_route_calculation_changes(
    payload: GeoRouteCalculate,
    route: GeoRoute,
) -> dict[str, str | float]:
    return {
        "origin": payload.origin,
        "destination": payload.destination,
        "distance_km": float(route.distance_km),
        "source": route.source,
    }


def _geo_route_calculation_summary(payload: GeoRouteCalculate) -> str:
    return f"试算路线：{payload.origin}到{payload.destination}"


def _geo_point_upsert_changes(
    payload: GeoPointUpsert,
    *,
    previous_route_count: int,
    current_route_count: int,
) -> dict[str, float | int]:
    return {
        "longitude": payload.longitude,
        "latitude": payload.latitude,
        "invalidated_routes": int(previous_route_count) - int(current_route_count),
    }


def _geo_point_upsert_summary(point: GeoPoint) -> str:
    return f"维护地点坐标：{point.query}"


def _geo_sync_changes(
    *,
    attempted: int,
    resolved: int,
    unresolved: int,
    created_matches: int,
    updated_matches: int,
) -> dict[str, int]:
    return {
        "attempted": attempted,
        "resolved": resolved,
        "unresolved": unresolved,
        "created_matches": created_matches,
        "updated_matches": updated_matches,
    }


def _geo_sync_summary(
    *,
    summary_prefix: str,
    resolved: int,
    unresolved: int,
) -> str:
    return f"{summary_prefix}：解析 {resolved} 个，未解析 {unresolved} 个"


def _geo_probe_changes(
    *,
    origin: str,
    destination: str,
    provider: str,
    distance_source: str | None,
    ready_for_matching: bool,
) -> dict[str, object]:
    return {
        "origin": origin,
        "destination": destination,
        "provider": provider,
        "distance_source": distance_source,
        "ready_for_matching": ready_for_matching,
    }
