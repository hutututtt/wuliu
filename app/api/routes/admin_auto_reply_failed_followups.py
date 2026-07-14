from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_markers import _content_contains_literal
from app.models import Customer, FollowUp


def _ensure_reply_failed_follow_up(
    db: Session,
    customer: Customer,
    detail: dict[str, str],
    content: str,
    *,
    match_id: int | None = None,
    notice_target: str | None = None,
) -> FollowUp:
    title = "企微回复失败，等待客户新消息"
    marker = (
        f"\nmatch:{match_id}:{notice_target}:reply_failed"
        if match_id and notice_target
        else ""
    )
    summary = (
        f"{detail.get('message') or '企业微信客服消息发送失败'}\n"
        f"建议：{detail.get('advice') or '-'}\n"
        f"未发送内容：{content}{marker}"
    )
    stmt = (
        select(FollowUp)
        .where(
            FollowUp.customer_id == customer.id,
            FollowUp.status == "open",
            FollowUp.follow_type == "reply_failed",
        )
        .order_by(FollowUp.id.desc())
        .limit(1)
    )
    if marker:
        stmt = stmt.where(_content_contains_literal(marker.strip()))
    else:
        stmt = stmt.where(~FollowUp.content.like("%:reply_failed%"))
    existing = db.scalar(stmt)
    if existing:
        existing.title = title
        existing.content = summary
        existing.due_at = datetime.now(UTC).replace(tzinfo=None)
        return existing
    follow_up = FollowUp(
        customer_id=customer.id,
        status="open",
        follow_type="reply_failed",
        title=title,
        content=summary,
        due_at=datetime.now(UTC).replace(tzinfo=None),
    )
    db.add(follow_up)
    db.flush()
    return follow_up


def _close_reply_failed_follow_ups(
    db: Session,
    customer_id: int,
    *,
    match_id: int | None = None,
    notice_target: str | None = None,
) -> int:
    stmt = select(FollowUp).where(
        FollowUp.customer_id == customer_id,
        FollowUp.status == "open",
        FollowUp.follow_type == "reply_failed",
    )
    if match_id and notice_target:
        marker = f"match:{match_id}:{notice_target}:reply_failed"
        stmt = stmt.where(_content_contains_literal(marker))
    else:
        stmt = stmt.where(~FollowUp.content.like("%:reply_failed%"))
    follow_ups = db.scalars(stmt).all()
    completed_at = datetime.now(UTC).replace(tzinfo=None)
    for follow_up in follow_ups:
        follow_up.status = "done"
        follow_up.completed_at = completed_at
    return len(follow_ups)
