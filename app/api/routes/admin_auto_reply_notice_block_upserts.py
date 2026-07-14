from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_markers import _content_contains_literal
from app.models import FollowUp


def _upsert_notice_block_follow_up(
    db: Session,
    *,
    customer_id: int,
    marker: str,
    title: str,
    content: str,
    due_at: datetime,
) -> bool:
    existing = db.scalar(
        select(FollowUp).where(
            FollowUp.customer_id == customer_id,
            FollowUp.status == "open",
            FollowUp.follow_type == "notice_blocked",
            _content_contains_literal(marker),
        )
    )
    if existing:
        changed = existing.title != title or existing.content != content
        if changed:
            existing.title = title
            existing.content = content
            existing.due_at = due_at
            db.flush()
        return changed
    db.add(
        FollowUp(
            customer_id=customer_id,
            status="open",
            follow_type="notice_blocked",
            title=title,
            content=content,
            due_at=due_at,
        )
    )
    db.flush()
    return True
