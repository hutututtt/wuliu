from sqlalchemy.orm import Session

from app.api.routes.admin_alert_models import _alert_item
from app.api.routes.admin_health_facades import _build_runtime_health_facade
from app.api.routes.admin_models import AlertItem


def _append_runtime_alerts(db: Session, alerts: list[AlertItem]) -> None:
    runtime = _build_runtime_health_facade(db)
    for item in runtime.items:
        if item.status == "ready":
            continue
        if item.key == "admin_auth":
            continue
        severity = "critical" if item.status == "down" else "warning"
        alerts.append(
            _alert_item(
                f"runtime_{item.key}",
                item.title,
                severity,
                "运行依赖",
                item.summary,
                detail=item.detail,
                next_step=item.next_step,
                command=item.command,
            )
        )
