from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import MatchRecord


def _match_status_counts_for_dashboard(db: Session) -> dict[str, int]:
    return {
        str(item.status or ""): int(item.total or 0)
        for item in db.execute(
            select(MatchRecord.status, func.count().label("total"))
            .group_by(MatchRecord.status)
        ).all()
    }
