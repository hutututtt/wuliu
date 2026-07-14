from app.core.config import settings
from app.services.geo_service import OFFLINE_POINTS


def _matching_implementation_status(
    cached_points: int,
    route_cache_count: int,
) -> list[dict[str, str]]:
    return [
        {
            "label": "经纬度解析",
            "status": "已接入" if settings.amap_web_key else "离线/手工可用",
            "detail": f"已缓存 {cached_points} 个坐标，内置 {len(OFFLINE_POINTS)} 个常用城市坐标。",
        },
        {
            "label": "道路距离",
            "status": "高德优先" if settings.amap_web_key else "估算兜底",
            "detail": f"已缓存 {route_cache_count} 条路线，匹配时优先复用缓存。",
        },
        {
            "label": "低质量复核",
            "status": "已上线",
            "detail": "匹配结果会标记地图可信、估算可用、需补坐标，成交前可人工补坐标。",
        },
    ]
