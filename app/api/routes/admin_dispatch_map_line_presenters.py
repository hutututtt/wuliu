import sys
from typing import Any

from app.api.routes.admin_models import DispatchMapLine, DispatchMapPoint
from app.models import Cargo, Driver, MatchRecord


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_summary_facade(match: MatchRecord) -> dict[str, Any]:
    return _admin_attr("_match_summary", lambda item: {})(match)


def _point_coordinate(point: DispatchMapPoint) -> dict[str, float]:
    return {"lng": point.longitude, "lat": point.latitude}


def _dispatch_line_tone(action_key: str | None, status_value: str) -> str:
    if status_value == "confirmed":
        return "success"
    if action_key in {"notify_now", "send_notice", "complete_trip"}:
        return "success"
    if action_key == "notice_failed":
        return "danger"
    if action_key in {"fill_geo", "complete_info", "confirm_time", "manual_review"}:
        return "warning"
    if status_value == "rejected":
        return "danger"
    return "info"


def _dispatch_match_line(
    match: MatchRecord,
    cargo: Cargo,
    driver: Driver,
    driver_point: DispatchMapPoint,
    pickup_point: DispatchMapPoint,
) -> DispatchMapLine:
    summary = _match_summary_facade(match)
    action = summary.get("action") or {}
    action_key = action.get("key")
    action_label = action.get("label")
    tone = _dispatch_line_tone(str(action_key) if action_key else None, match.status)
    route_parts = [item for item in [cargo.from_city, cargo.to_city] if item]
    route_title = " → ".join(route_parts) or f"匹配 #{match.id}"
    driver_title = driver.driver_name or driver.plate_number or f"司机 #{driver.id}"
    score = round(float(match.score or 0), 2)
    return DispatchMapLine(
        id=f"match:{match.id}:driver-cargo",
        match_id=match.id,
        kind="driver_cargo",
        from_point_id=driver_point.id,
        to_point_id=pickup_point.id,
        coordinates=[_point_coordinate(driver_point), _point_coordinate(pickup_point)],
        title=f"{driver_title} ↔ {route_title}",
        subtitle=f"{score:g}分 / {action_label or '待调度'}",
        status=match.status,
        score=score,
        action_key=str(action_key) if action_key else None,
        action_label=str(action_label) if action_label else None,
        tone=tone,
        updated_at=match.updated_at,
    )
