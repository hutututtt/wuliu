from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MatchRecord


_NOTICE_SYNC_FINAL_STATUSES = {"confirmed", "completed", "rejected", "superseded"}


def _match_notice_sync_mode(sync_notice_follow_ups: bool | str) -> str:
    if sync_notice_follow_ups is True:
        return "full"
    if sync_notice_follow_ups is False:
        return "none"
    return str(sync_notice_follow_ups)


def _match_notice_sync_is_final(match: MatchRecord) -> bool:
    return match.status in _NOTICE_SYNC_FINAL_STATUSES


def _notice_block_sync_source_matches(db: Session) -> list[MatchRecord]:
    return list(
        db.scalars(
            select(MatchRecord)
            .where(MatchRecord.status == "recommended")
            .order_by(MatchRecord.id.desc())
            .limit(500)
        ).all()
    )
