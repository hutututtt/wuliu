from datetime import UTC, datetime

from app.api.routes.admin_models import AlertItem, AlertsRead


def _alert_item(
    key: str,
    title: str,
    severity: str,
    source: str,
    summary: str,
    *,
    detail: str | None = None,
    next_step: str | None = None,
    command: str | None = None,
    count: int = 1,
) -> AlertItem:
    return AlertItem(
        key=key,
        title=title,
        severity=severity,
        tone="danger" if severity == "critical" else "warning" if severity == "warning" else "ok",
        source=source,
        summary=summary,
        detail=detail,
        next_step=next_step,
        command=command,
        count=count,
        created_at=datetime.now(UTC),
    )


def _alerts_read(alerts: list[AlertItem]) -> AlertsRead:
    severity_order = {"critical": 0, "warning": 1, "info": 2}
    alerts.sort(key=lambda item: (severity_order.get(item.severity, 9), -item.count, item.key))
    critical_count = sum(1 for item in alerts if item.severity == "critical")
    warning_count = sum(1 for item in alerts if item.severity == "warning")
    info_count = sum(1 for item in alerts if item.severity == "info")
    return AlertsRead(
        generated_at=datetime.now(UTC),
        status="critical" if critical_count else "warning" if warning_count else "ready",
        critical_count=critical_count,
        warning_count=warning_count,
        info_count=info_count,
        items=alerts,
    )
