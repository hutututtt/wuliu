from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_customer_summary_activity_stats import (
    _customer_summary_activity_stats,
)
from app.api.routes.admin_customer_summary_count_stats import _customer_summary_count_stats
from app.models import Cargo, Driver, MatchRecord, Message


def _customer_summary_stats(
    db: Session,
    customer_id: int,
    *,
    recent_messages: list[Message],
    cargo_items: list[Cargo],
    drivers: list[Driver],
    sessions: list[object],
    matches: list[MatchRecord],
    all_matches: list[MatchRecord],
    open_follow_ups: list[Any],
) -> dict[str, object]:
    return {
        **_customer_summary_count_stats(
            db,
            customer_id,
            cargo_items=cargo_items,
            drivers=drivers,
            sessions=sessions,
        ),
        "matches": len(all_matches),
        "confirmed_matches": sum(1 for item in all_matches if item.status == "confirmed"),
        "completed_matches": sum(1 for item in all_matches if item.status == "completed"),
        **_customer_summary_activity_stats(
            recent_messages=recent_messages,
            cargo_items=cargo_items,
            drivers=drivers,
            matches=matches,
            open_follow_ups=open_follow_ups,
        ),
    }
