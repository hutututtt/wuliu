from typing import Any

from app.api.routes.admin_models import ProjectHealthItem
from app.api.routes.admin_project_health_presenters import _project_health_item


def _map_health_item(
    *,
    current_settings: Any,
    geo_status: dict[str, Any],
) -> ProjectHealthItem:
    return _project_health_item(
        "map",
        "地图能力",
        "ready" if current_settings.amap_js_key else "warning",
        "ok" if current_settings.amap_js_key else "warning",
        (
            f"地图页可用；坐标已解析 {geo_status.get('resolved_locations', 0)}/"
            f"{geo_status.get('locations_seen', 0)}，JS Key "
            f"{'已配置' if current_settings.amap_js_key else '未配置'}。"
        ),
        next_step=None
        if current_settings.amap_js_key and not geo_status.get("unresolved_locations")
        else "补 AMAP_JS_KEY/安全密钥，并在系统状态里同步或手工维护缺失坐标。",
        priority=78,
    )
