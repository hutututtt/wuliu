from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.admin_stats import (
    count_follow_ups_by_type as _count_follow_ups_by_type,
    status_counts as _status_counts,
)
from app.models import BusinessSession, Cargo, Driver, Message


def _customer_summary_count_stats(
    db: Session,
    customer_id: int,
    *,
    cargo_items: list[Cargo],
    drivers: list[Driver],
    sessions: list[object],
) -> dict[str, object]:
    return {
        "messages": db.scalar(
            select(func.count()).select_from(Message).where(Message.customer_id == customer_id)
        )
        or 0,
        "cargo": db.scalar(
            select(func.count()).select_from(Cargo).where(Cargo.customer_id == customer_id)
        )
        or 0,
        "drivers": db.scalar(
            select(func.count()).select_from(Driver).where(Driver.customer_id == customer_id)
        )
        or 0,
        "sessions": db.scalar(
            select(func.count())
            .select_from(BusinessSession)
            .where(BusinessSession.customer_id == customer_id)
        )
        or 0,
        "follow_up_types": _count_follow_ups_by_type(
            db, customer_id=customer_id, status_value="open"
        ),
        "cargo_status": _status_counts(cargo_items),
        "driver_status": _status_counts(drivers),
        "session_status": _status_counts(sessions),
    }
