from collections.abc import Callable
from datetime import UTC, datetime

from app.api.routes.admin_models import RuntimeHealthItem


def _runtime_health_item(
    key: str,
    title: str,
    status_value: str,
    tone: str,
    summary: str,
    *,
    detail: str | None = None,
    next_step: str | None = None,
    command: str | None = None,
    checked_at: datetime | None = None,
    latency_ms: int | None = None,
) -> RuntimeHealthItem:
    return RuntimeHealthItem(
        key=key,
        title=title,
        status=status_value,
        tone=tone,
        summary=summary,
        detail=detail,
        next_step=next_step,
        command=command,
        checked_at=checked_at or datetime.now(UTC),
        latency_ms=latency_ms,
    )


def _timed_check(callable_check: Callable[[], object]) -> tuple[bool, int, str | None]:
    started_at = datetime.now(UTC)
    try:
        callable_check()
    except Exception as exc:  # noqa: BLE001 - diagnostics must report dependency errors.
        latency_ms = round((datetime.now(UTC) - started_at).total_seconds() * 1000)
        return False, latency_ms, str(exc)
    latency_ms = round((datetime.now(UTC) - started_at).total_seconds() * 1000)
    return True, latency_ms, None
