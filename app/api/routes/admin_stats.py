from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Cargo, Driver, FollowUp, MatchRecord, Vehicle


def count_by_status(
    db: Session, model: type[Cargo] | type[Driver] | type[FollowUp] | type[MatchRecord] | type[Vehicle]
) -> dict[str, int]:
    # Driver 不再有 status 列，改为统计 Vehicle
    if model is Driver:
        rows = db.execute(select(Vehicle.status, func.count()).group_by(Vehicle.status)).all()
    else:
        rows = db.execute(select(model.status, func.count()).group_by(model.status)).all()
    return {str(status or "unknown"): int(count) for status, count in rows}


def count_follow_ups_by_type(
    db: Session, customer_id: int | None = None, status_value: str | None = None
) -> dict[str, int]:
    stmt = select(FollowUp.follow_type, func.count()).group_by(FollowUp.follow_type)
    if customer_id is not None:
        stmt = stmt.where(FollowUp.customer_id == customer_id)
    if status_value is not None:
        stmt = stmt.where(FollowUp.status == status_value)
    rows = db.execute(stmt).all()
    return {str(follow_type or "unknown"): int(count) for follow_type, count in rows}


def status_counts(items: list[object]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        status_value = str(getattr(item, "status", None) or "unknown")
        counts[status_value] = counts.get(status_value, 0) + 1
    return counts
