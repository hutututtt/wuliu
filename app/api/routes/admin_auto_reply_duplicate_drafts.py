from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_markers import _auto_reply_draft_marker_groups
from app.models import FollowUp


def _close_duplicate_auto_reply_drafts(
    db: Session,
    follow_up: FollowUp,
) -> int:
    sent_groups = _auto_reply_draft_marker_groups(follow_up.content)
    if not sent_groups:
        return 0
    candidates = db.scalars(
        select(FollowUp).where(
            FollowUp.customer_id == follow_up.customer_id,
            FollowUp.status == "open",
            FollowUp.follow_type == "auto_reply",
            FollowUp.id != follow_up.id,
            or_(
                FollowUp.content.like("%business_session:%:auto_reply_draft%"),
                FollowUp.content.like("%match:%:missing_reply_draft%"),
            ),
        )
    ).all()
    completed_at = datetime.now(UTC).replace(tzinfo=None)
    closed = 0
    for candidate in candidates:
        candidate_groups = _auto_reply_draft_marker_groups(candidate.content)
        if not candidate_groups or not candidate_groups.issubset(sent_groups):
            continue
        candidate.status = "done"
        candidate.completed_at = completed_at
        candidate.content = (
            f"{candidate.content or ''}\n已由跟进 #{follow_up.id} 发送，重复草稿自动关闭。"
        ).strip()
        closed += 1
    if closed:
        db.flush()
    return closed
