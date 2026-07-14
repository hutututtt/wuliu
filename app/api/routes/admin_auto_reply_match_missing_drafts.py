from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_markers import _match_missing_reply_marker
from app.api.routes.admin_auto_reply_match_missing_draft_state import _close_duplicate_match_missing_reply_drafts, _open_match_missing_reply_drafts, _refresh_match_missing_reply_draft
from app.api.routes.admin_auto_reply_match_missing_payloads import _match_missing_reply_draft_content, _match_missing_reply_draft_title
from app.models import Customer, FollowUp, MatchRecord


def _close_match_missing_reply_draft(
    db: Session,
    customer_id: int,
    match_id: int,
    target: str,
    reason: str,
) -> bool:
    marker = _match_missing_reply_marker(match_id, target)
    follow_ups = _open_match_missing_reply_drafts(
        db,
        customer_id=customer_id,
        marker=marker,
    )
    completed_at = datetime.now(UTC).replace(tzinfo=None)
    for follow_up in follow_ups:
        follow_up.status = "done"
        follow_up.completed_at = completed_at
        follow_up.content = f"{follow_up.content or ''}\n{reason}".strip()
    if follow_ups:
        db.flush()
    return bool(follow_ups)


def _ensure_match_missing_reply_draft(
    db: Session,
    customer_id: int,
    match: MatchRecord,
    target: str,
    suggested_reply: str,
    missing_fields: list[str],
) -> bool:
    if not suggested_reply or not missing_fields:
        return False
    marker = _match_missing_reply_marker(match.id, target)
    customer = db.get(Customer, customer_id)
    title = _match_missing_reply_draft_title(customer, customer_id)
    content = _match_missing_reply_draft_content(
        match=match,
        target=target,
        suggested_reply=suggested_reply,
        missing_fields=missing_fields,
        marker=marker,
    )
    existing_drafts = _open_match_missing_reply_drafts(
        db,
        customer_id=customer_id,
        marker=marker,
    )
    existing = existing_drafts[0] if existing_drafts else None
    due_at = datetime.now(UTC).replace(tzinfo=None)
    duplicate_closed = _close_duplicate_match_missing_reply_drafts(existing_drafts[1:])
    if existing:
        changed = _refresh_match_missing_reply_draft(
            existing,
            title=title,
            content=content,
            due_at=due_at,
            duplicate_closed=duplicate_closed,
        )
        if duplicate_closed:
            db.flush()
        return changed
    db.add(
        FollowUp(
            customer_id=customer_id,
            status="open",
            follow_type="auto_reply",
            title=title,
            content=content,
            due_at=due_at,
        )
    )
    db.flush()
    return True
