from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_markers import (
    _SessionMissingReplyDraftCandidate,
    _content_contains_literal,
)
from app.api.routes.admin_auto_reply_session_draft_payloads import (
    _session_missing_reply_draft_content,
    _session_missing_reply_draft_result_items,
    _session_missing_reply_draft_title,
)
from app.api.routes.admin_auto_reply_session_draft_context import (
    _session_missing_reply_draft_context,
)
from app.models import BusinessSession, FollowUp


def _open_session_missing_reply_draft_candidates(
    db: Session,
    candidates: list[_SessionMissingReplyDraftCandidate],
) -> list[tuple[FollowUp, bool, str, list[str], BusinessSession]]:
    context = _session_missing_reply_draft_context(db, candidates)
    if context is None:
        return []
    candidates = context.candidates
    title = _session_missing_reply_draft_title(context.customer)
    content = _session_missing_reply_draft_content(candidates)
    now = datetime.now(UTC).replace(tzinfo=None)
    created = False
    if context.existing:
        follow_up = context.existing
        follow_up.status = "open"
        follow_up.title = title
        follow_up.content = content
        follow_up.due_at = now
        follow_up.completed_at = None
    else:
        follow_up = FollowUp(
            customer_id=context.customer_id,
            status="open",
            follow_type="auto_reply",
            title=title,
            content=content,
            due_at=now,
        )
        db.add(follow_up)
        db.flush()
        created = True
    duplicate_follow_ups = db.scalars(
        select(FollowUp)
        .where(
            FollowUp.customer_id == context.customer_id,
            FollowUp.follow_type == "auto_reply",
            FollowUp.status == "open",
            FollowUp.id != follow_up.id,
            or_(*[_content_contains_literal(candidate.marker) for candidate in candidates]),
        )
        .order_by(FollowUp.id.asc())
    ).all()
    for duplicate in duplicate_follow_ups:
        duplicate.status = "done"
        duplicate.completed_at = now
        duplicate.content = (
            f"{duplicate.content or ''}\n已合并到新的自动追问草稿 #{follow_up.id}。"
        ).strip()
    return _session_missing_reply_draft_result_items(
        follow_up,
        created=created,
        candidates=candidates,
    )
