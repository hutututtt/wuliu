from typing import Any

from app.api.routes.admin_models import ProjectHealthItem
from app.api.routes.admin_project_health_item_groups import (
    _project_health_business_items,
    _project_health_platform_items,
    _project_health_wecom_items,
)
from app.api.routes.admin_project_health_readiness import (
    _project_health_ai_ready,
    _project_health_wecom_configured,
)


def _project_health_items(
    *,
    current_settings: Any,
    latest_sync: dict[str, Any],
    latest_audit_sync: dict[str, Any],
    geo_status: dict[str, Any],
    notice_queue: dict[str, Any],
    metrics: dict[str, int],
) -> list[ProjectHealthItem]:
    total_notice_queue = notice_queue.get("total") or {}
    notice_failure_count = int(total_notice_queue.get("failed") or 0)
    total_messages = metrics["total_messages"]

    wecom_configured = _project_health_wecom_configured(current_settings)
    ai_ready = _project_health_ai_ready(current_settings)
    return [
        *_project_health_wecom_items(
            current_settings=current_settings,
            latest_sync=latest_sync,
            latest_audit_sync=latest_audit_sync,
            total_messages=total_messages,
            wecom_configured=wecom_configured,
        ),
        *_project_health_business_items(
            current_settings=current_settings,
            geo_status=geo_status,
            total_notice_queue=total_notice_queue,
            metrics=metrics,
            notice_failure_count=notice_failure_count,
        ),
        *_project_health_platform_items(
            current_settings=current_settings,
            ai_ready=ai_ready,
        ),
    ]
