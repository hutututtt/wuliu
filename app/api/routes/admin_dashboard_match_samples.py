from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MatchRecord

DASHBOARD_MATCH_SAMPLE_LIMIT = 2000


def _recent_match_sample(
    db: Session,
    statuses: list[str] | tuple[str, ...],
    *,
    limit: int = DASHBOARD_MATCH_SAMPLE_LIMIT,
    sort_by: str = "id",
) -> list[MatchRecord]:
    order_clause = (
        MatchRecord.updated_at.desc()
        if sort_by == "updated_at"
        else MatchRecord.id.desc()
    )
    return list(
        db.scalars(
            select(MatchRecord)
            .where(MatchRecord.status.in_(statuses))
            .order_by(order_clause)
            .limit(limit)
        ).all()
    )
