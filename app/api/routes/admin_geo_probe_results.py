from collections.abc import Callable
from typing import Any

from app.api.routes.admin_models import GeoProbeRead


def _geo_probe_message(
    *,
    ready: bool,
    distance_source: str,
    amap_configured: bool,
) -> str:
    if not ready:
        return "起点或终点无法解析坐标，请配置 AMAP_WEB_KEY 后同步，或在后台手工维护坐标。"
    if distance_source == "amap_driving":
        return "高德地理编码和驾车路线可用，后续匹配会优先使用真实道路距离。"
    if amap_configured:
        return "坐标可用；高德驾车路线未返回时，系统已降级为本地道路距离估算。"
    return "未配置高德 Key，当前使用内置/手工坐标和本地道路距离估算。"


def _geo_probe_summary(*, origin: str, destination: str) -> str:
    return f"测试地图接口：{origin}到{destination}"


def _geo_probe_read(
    *,
    amap_configured: bool,
    origin: str,
    destination: str,
    origin_point: Any,
    destination_point: Any,
    metrics: dict[str, Any] | None,
    route_cached: bool,
    ready_for_matching: bool,
    message: str,
    geo_point_payload: Callable[[Any], dict[str, float] | None],
) -> GeoProbeRead:
    return GeoProbeRead(
        amap_configured=amap_configured,
        provider="高德 Web 服务" if amap_configured else "本地离线坐标",
        origin=origin,
        destination=destination,
        origin_resolved=origin_point is not None,
        destination_resolved=destination_point is not None,
        origin_coordinate=geo_point_payload(origin_point),
        destination_coordinate=geo_point_payload(destination_point),
        origin_source=origin_point.source if origin_point else None,
        destination_source=destination_point.source if destination_point else None,
        distance_km=round(float(metrics["distance_km"]), 1) if metrics else None,
        straight_distance_km=round(float(metrics["straight_distance_km"]), 1)
        if metrics
        else None,
        duration_minutes=round(float(metrics["duration_minutes"]))
        if metrics and metrics.get("duration_minutes") is not None
        else None,
        distance_source=metrics.get("distance_source") if metrics else None,
        route_cached=route_cached,
        ready_for_matching=ready_for_matching,
        message=message,
    )
