from datetime import UTC, datetime

from app.api.routes.admin_models import RuntimeHealthItem, RuntimeHealthRead


def _runtime_health_counts(items: list[RuntimeHealthItem]) -> tuple[int, int, int]:
    ready_count = sum(1 for item in items if item.status == "ready")
    warning_count = sum(1 for item in items if item.status == "warning")
    down_count = sum(1 for item in items if item.status == "down")
    return ready_count, warning_count, down_count


def _runtime_health_status(*, warning_count: int, down_count: int) -> str:
    return "down" if down_count else "warning" if warning_count else "ready"


def _runtime_health_read(items: list[RuntimeHealthItem]) -> RuntimeHealthRead:
    ready_count, warning_count, down_count = _runtime_health_counts(items)
    return RuntimeHealthRead(
        generated_at=datetime.now(UTC),
        status=_runtime_health_status(
            warning_count=warning_count,
            down_count=down_count,
        ),
        ready_count=ready_count,
        warning_count=warning_count,
        down_count=down_count,
        items=items,
    )
