from app.core.config import settings
from app.services.geo_service import OFFLINE_POINTS


def _geo_status_payload(
    *,
    provider_plan: dict,
    cached_points: int,
    cached_routes: int,
    locations: list[str],
    resolved: int,
    unresolved: list[str],
) -> dict:
    return {
        "amap_configured": bool(settings.amap_web_key),
        "provider": "高德 Web 服务" if settings.amap_web_key else "本地离线坐标",
        "selected_provider": provider_plan["selected_provider"],
        "free_quota_summary": provider_plan["free_quota_summary"],
        "offline_points": len(OFFLINE_POINTS),
        "cached_points": cached_points,
        "cached_routes": cached_routes,
        "distance_mode": "amap_driving" if settings.amap_web_key else "estimated_road",
        "locations_seen": len(locations),
        "resolved_locations": resolved,
        "unresolved_locations": unresolved[:20],
    }
