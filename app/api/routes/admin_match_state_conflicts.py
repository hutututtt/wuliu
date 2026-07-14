from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import MatchRecord


def _confirmed_match_conflict_records(
    db: Session,
    match: MatchRecord,
) -> list[MatchRecord]:
    return db.scalars(
        select(MatchRecord).where(
            MatchRecord.id != match.id,
            MatchRecord.status == "recommended",
            or_(
                MatchRecord.cargo_id == match.cargo_id,
                MatchRecord.vehicle_id == match.vehicle_id,
            ),
        )
    ).all()
