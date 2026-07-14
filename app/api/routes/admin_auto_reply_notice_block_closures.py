from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_marker_parsing import _match_missing_reply_marker
from app.api.routes.admin_auto_reply_markers import _content_contains_literal
from app.models import FollowUp


def _close_notice_block_follow_up(
    db: Session,
    customer_id: int | None,
    match_id: int,
    target: str,
) -> bool:
    if not customer_id:
        return False
    marker = f"match:{match_id}:{target}:notice_blocked"
    missing_reply_marker = _match_missing_reply_marker(match_id, target)
    follow_ups = db.scalars(
        select(FollowUp).where(
            FollowUp.customer_id == customer_id,
            FollowUp.status == "open",
            or_(
                (
                    (FollowUp.follow_type == "notice_blocked")
                    & _content_contains_literal(marker)
                ),
                (
                    (FollowUp.follow_type == "auto_reply")
                    & _content_contains_literal(missing_reply_marker)
                ),
            ),
        )
    ).all()
    completed_at = datetime.now(UTC).replace(tzinfo=None)
    for follow_up in follow_ups:
        follow_up.status = "done"
        follow_up.completed_at = completed_at
        if follow_up.follow_type == "auto_reply":
            follow_up.content = (
                f"{follow_up.content or ''}\n匹配资料已补齐，自动关闭。"
            ).strip()
    if follow_ups:
        db.flush()
    return bool(follow_ups)
