from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_markers import _content_contains_literal
from app.models import FollowUp


def _record_sent_auto_reply_history(
    db: Session,
    *,
    customer_id: int,
    content: str,
    marker_block: str,
) -> bool:
    markers = [line.strip() for line in marker_block.splitlines() if line.strip()]
    if not markers:
        return False
    existing = db.scalar(
        select(FollowUp)
        .where(
            FollowUp.customer_id == customer_id,
            FollowUp.follow_type == "auto_reply",
            FollowUp.title == "自动追问已发送",
            *[_content_contains_literal(marker) for marker in markers],
        )
        .limit(1)
    )
    now = datetime.now(UTC).replace(tzinfo=None)
    if existing:
        existing.status = "done"
        existing.content = f"已人工发送：{content}\n{marker_block}"
        existing.due_at = now
        existing.completed_at = now
        return True
    db.add(
        FollowUp(
            customer_id=customer_id,
            status="done",
            follow_type="auto_reply",
            title="自动追问已发送",
            content=f"已人工发送：{content}\n{marker_block}",
            due_at=now,
            completed_at=now,
        )
    )
    return True
