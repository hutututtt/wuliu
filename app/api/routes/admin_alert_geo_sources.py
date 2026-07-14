from sqlalchemy.orm import Session

from app.api.routes.admin_alert_models import _alert_item
from app.api.routes.admin_health_facades import _get_geo_status_facade
from app.api.routes.admin_models import AlertItem


def _append_geo_alerts(db: Session, alerts: list[AlertItem]) -> None:
    geo_status = _get_geo_status_facade(db)
    unresolved_value = geo_status.get("unresolved_locations") or 0
    unresolved_locations = (
        len(unresolved_value) if isinstance(unresolved_value, list) else int(unresolved_value)
    )
    if not unresolved_locations:
        return
    alerts.append(
        _alert_item(
            "geo_unresolved",
            "地点未解析",
            "warning",
            "地图能力",
            f"有 {unresolved_locations} 个业务地点缺少可靠坐标。",
            next_step="在系统状态里同步地点，或手工维护园区/工厂坐标后重新匹配。",
            command="curl -X POST http://127.0.0.1:8000/api/admin/geo/missing-match-locations/sync",
            count=unresolved_locations,
        )
    )
