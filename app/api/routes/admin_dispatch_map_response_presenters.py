import sys
from datetime import UTC, datetime
from typing import Any

from app.api.routes.admin_models import DispatchMapLine, DispatchMapPoint, DispatchMapRead
from app.core.config import settings


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _settings():
    return _admin_attr("settings", settings)


def _dispatch_map_response(
    *,
    mode: str,
    points_by_id: dict[str, DispatchMapPoint],
    lines: list[DispatchMapLine],
    warnings: list[str],
) -> DispatchMapRead:
    current_settings = _settings()
    points = sorted(
        points_by_id.values(),
        key=lambda item: (
            {"driver_current": 0, "cargo_pickup": 1, "cargo_dropoff": 2}.get(item.role, 9),
            item.updated_at or datetime.min,
        ),
        reverse=False,
    )
    return DispatchMapRead(
        amap_js_key_configured=bool(current_settings.amap_js_key),
        amap_js_key=current_settings.amap_js_key or None,
        amap_security_js_code_configured=bool(current_settings.amap_security_js_code),
        amap_security_js_code=current_settings.amap_security_js_code or None,
        mode=mode,
        generated_at=datetime.now(UTC),
        points=points,
        lines=lines,
        stats={
            "points": len(points),
            "drivers": sum(1 for item in points if item.role == "driver_current"),
            "cargo_pickups": sum(1 for item in points if item.role == "cargo_pickup"),
            "cargo_dropoffs": sum(1 for item in points if item.role == "cargo_dropoff"),
            "lines": len(lines),
            "matches": len({item.match_id for item in lines}),
            "warnings": len(warnings),
        },
        warnings=warnings[:80],
    )
