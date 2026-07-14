from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.admin_customer_queries import _notice_related_matches_for_customer
from app.api.routes.admin_customer_summary import _match_read_facade
from app.models import FollowUp


def _open_notice_block_follow_up_count(db: Session, customer_id: int) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(FollowUp)
            .where(
                FollowUp.customer_id == customer_id,
                FollowUp.status == "open",
                FollowUp.follow_type == "notice_blocked",
            )
        )
        or 0
    )


def _sync_customer_notice_follow_ups(db: Session, customer_id: int) -> None:
    for match in _notice_related_matches_for_customer(db, customer_id):
        _match_read_facade(db, match)


def _unblocked_notice_follow_up_change(
    before: int,
    after: int,
) -> dict[str, int] | None:
    if max(0, int(before) - int(after)) <= 0:
        return None
    return {"old": int(before), "new": int(after)}
