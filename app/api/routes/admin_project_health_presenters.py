from datetime import UTC, datetime

from app.api.routes.admin_models import ProjectHealthItem, ProjectHealthRead


def _project_health_item(
    key: str,
    title: str,
    status_value: str,
    tone: str,
    summary: str,
    *,
    next_step: str | None = None,
    priority: int = 0,
) -> ProjectHealthItem:
    return ProjectHealthItem(
        key=key,
        title=title,
        status=status_value,
        tone=tone,
        summary=summary,
        next_step=next_step,
        priority=priority,
    )


def _project_health_read(items: list[ProjectHealthItem]) -> ProjectHealthRead:
    ready_count = sum(1 for item in items if item.status == "ready")
    warning_count = sum(1 for item in items if item.status == "warning")
    missing_count = sum(1 for item in items if item.status == "missing")
    completion_score = round((ready_count / len(items)) * 100)
    next_actions = sorted(
        [item for item in items if item.status != "ready"],
        key=lambda item: item.priority,
        reverse=True,
    )[:5]
    return ProjectHealthRead(
        generated_at=datetime.now(UTC),
        completion_score=completion_score,
        ready_count=ready_count,
        warning_count=warning_count,
        missing_count=missing_count,
        items=items,
        next_actions=next_actions,
    )
