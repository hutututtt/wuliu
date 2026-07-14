from typing import Any

from app.api.routes.admin_models import ProjectHealthItem
from app.api.routes.admin_project_health_business_item_builders import (
    _attachments_health_item,
    _map_health_item,
    _matching_health_item,
    _notice_health_item,
    _session_parser_health_item,
)


def _project_health_business_items(
    *,
    current_settings: Any,
    geo_status: dict[str, Any],
    total_notice_queue: dict[str, Any],
    metrics: dict[str, int],
    notice_failure_count: int,
) -> list[ProjectHealthItem]:
    return [
        _session_parser_health_item(metrics),
        _matching_health_item(metrics),
        _map_health_item(current_settings=current_settings, geo_status=geo_status),
        _notice_health_item(
            total_notice_queue=total_notice_queue,
            metrics=metrics,
            notice_failure_count=notice_failure_count,
        ),
        _attachments_health_item(metrics),
    ]
