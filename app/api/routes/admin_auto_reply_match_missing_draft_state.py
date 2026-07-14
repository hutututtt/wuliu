from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_markers import _content_contains_literal
from app.models import FollowUp


def _open_match_missing_reply_drafts(
    db: Session,
    *,
    customer_id: int,
    marker: str,
) -> list[FollowUp]:
    return list(
        db.scalars(
            select(FollowUp)
            .where(
                FollowUp.customer_id == customer_id,
                FollowUp.status == "open",
                FollowUp.follow_type == "auto_reply",
                _content_contains_literal(marker),
            )
            .order_by(FollowUp.id.desc())
        ).all()
    )


def _close_duplicate_match_missing_reply_drafts(
    duplicates: list[FollowUp],
) -> bool:
    completed_at = datetime.now(UTC).replace(tzinfo=None)
    for duplicate in duplicates:
        duplicate.status = "done"
        duplicate.completed_at = completed_at
        duplicate.content = (
            f"{duplicate.content or ''}\n同一匹配侧已有更新后的补资料草稿，重复草稿自动关闭。"
        ).strip()
    return bool(duplicates)


def _refresh_match_missing_reply_draft(
    follow_up: FollowUp,
    *,
    title: str,
    content: str,
    due_at,
    duplicate_closed: bool,
) -> bool:
    changed = (
        follow_up.title != title
        or follow_up.content != content
        or follow_up.status != "open"
        or follow_up.completed_at is not None
        or duplicate_closed
    )
    follow_up.title = title
    follow_up.content = content
    follow_up.status = "open"
    follow_up.due_at = due_at
    follow_up.completed_at = None
    return changed
