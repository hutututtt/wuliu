from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_notice_block_closures import (
    _close_notice_block_follow_up,
)
from app.api.routes.admin_auto_reply_match_missing_drafts import (
    _close_match_missing_reply_draft,
    _ensure_match_missing_reply_draft,
)
from app.api.routes.admin_auto_reply_notice_block_draft_sync import (
    _sync_notice_block_missing_reply_draft,
)
from app.api.routes.admin_auto_reply_notice_block_payloads import (
    _notice_block_content,
    _notice_block_marker,
    _notice_block_title,
)
from app.api.routes.admin_auto_reply_notice_block_prompts import (
    _match_notice_reply_prompt,
    admin_attr,
)
from app.api.routes.admin_auto_reply_notice_block_upserts import (
    _upsert_notice_block_follow_up,
)
from app.models import MatchRecord


def _ensure_notice_block_follow_up(
    db: Session,
    customer_id: int | None,
    match: MatchRecord,
    target: str,
    reason: str | None,
) -> bool:
    if not customer_id or not reason:
        return False
    marker = _notice_block_marker(match.id, target)
    reply_prompt = admin_attr("_match_notice_reply_prompt", _match_notice_reply_prompt)(
        match, target
    )
    draft_changed = _sync_notice_block_missing_reply_draft(
        db,
        customer_id,
        match,
        target,
        reply_prompt,
    )
    title = _notice_block_title(target)
    content = _notice_block_content(
        match_id=match.id,
        target=target,
        reason=reason,
        reply_prompt=reply_prompt,
    )
    due_at = datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1)
    follow_up_changed = _upsert_notice_block_follow_up(
        db,
        customer_id=customer_id,
        marker=marker,
        title=title,
        content=content,
        due_at=due_at,
    )
    return follow_up_changed or draft_changed
