from datetime import UTC, datetime
from typing import Any

from app.models import Cargo, Driver, MatchRecord, Message


def _customer_summary_activity_stats(
    *,
    recent_messages: list[Message],
    cargo_items: list[Cargo],
    drivers: list[Driver],
    matches: list[MatchRecord],
    open_follow_ups: list[Any],
) -> dict[str, object]:
    now = datetime.now(UTC).replace(tzinfo=None)
    overdue_follow_ups = [
        item for item in open_follow_ups if item.due_at is not None and item.due_at < now
    ]
    latest_message_at = recent_messages[0].created_at if recent_messages else None
    latest_business_at = max(
        [
            item.updated_at
            for item in [*cargo_items, *drivers, *matches]
            if getattr(item, "updated_at", None) is not None
        ],
        default=None,
    )
    return {
        "open_follow_ups": len(open_follow_ups),
        "overdue_follow_ups": len(overdue_follow_ups),
        "latest_message_at": latest_message_at,
        "latest_business_at": latest_business_at,
    }
