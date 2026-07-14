from datetime import datetime

from app.api.routes.admin_models import MatchNoticeQueueItem


def _notice_scan_bounds(limit: int) -> tuple[int, int]:
    batch_size = max(limit * 4, 200)
    max_scan = min(max(limit * 40, 2000), 10000)
    return batch_size, max_scan


def _notice_queue_sort_key(item: MatchNoticeQueueItem) -> tuple[int, datetime]:
    status_rank = {
        "failed": 0,
        "stale": 1,
        "drafted": 2,
        "blocked": 3,
        "unnotified": 4,
        "sent": 5,
    }.get(item.status, 9)
    return status_rank, item.updated_at or datetime.min


def _notice_targets(target: str | None) -> list[str]:
    return [target] if target else ["cargo", "driver"]


def _notice_display_status(status_value: str) -> str:
    return status_value


def _notice_status_matches_filter(
    *,
    status_filter: str | None,
    status_value: str,
    display_status: str,
) -> bool:
    if status_filter == "failed":
        return status_value == "failed"
    if status_filter == "sent":
        return status_value in {"sent", "manual_sent"}
    if status_filter:
        return display_status == status_filter
    return True
