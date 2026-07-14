from typing import Any

from app.api.routes.admin_match_formatters import _missing_geo_locations
from app.api.routes.admin_match_summary_sources import _match_summary_sources


def _match_geo_quality(
    pickup: dict[str, Any],
    destination: dict[str, Any],
    route_alignment: dict[str, Any],
    detour: dict[str, Any],
) -> tuple[str, str, str, list[str]]:
    distance_sources, coordinate_sources = _match_summary_sources(
        pickup,
        destination,
        route_alignment,
    )
    unresolved_verdicts = {
        pickup.get("verdict"),
        destination.get("verdict"),
        route_alignment.get("verdict"),
        detour.get("verdict"),
    } & {"missing", "unresolved", "cargo_missing", "driver_missing"}
    missing_locations = _missing_geo_locations(pickup, destination, route_alignment)
    if unresolved_verdicts or (not distance_sources and not coordinate_sources):
        geo_quality = "low"
        geo_quality_label = "需补坐标"
        if missing_locations:
            geo_review_note = f"建议补充坐标：{'、'.join(missing_locations[:4])}。"
        else:
            geo_review_note = "地点坐标或路线距离缺失，建议补充详细地址或手工坐标后重跑匹配。"
    elif "amap_driving" in distance_sources or "amap" in coordinate_sources:
        geo_quality = "high"
        geo_quality_label = "地图可信"
        geo_review_note = "已使用高德坐标或驾车路线，距离可信度较高。"
    else:
        geo_quality = "medium"
        geo_quality_label = "估算可用"
        geo_review_note = "当前使用离线/手工坐标和道路距离估算，适合排序，成交前建议人工复核。"
    return geo_quality, geo_quality_label, geo_review_note, missing_locations
