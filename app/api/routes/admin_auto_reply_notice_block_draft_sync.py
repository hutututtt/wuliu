from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_match_missing_drafts import (
    _close_match_missing_reply_draft,
    _ensure_match_missing_reply_draft,
)
from app.api.routes.admin_auto_reply_notice_block_payloads import (
    _notice_block_missing_fields,
)
from app.models import MatchRecord


def _sync_notice_block_missing_reply_draft(
    db: Session,
    customer_id: int,
    match: MatchRecord,
    target: str,
    reply_prompt: dict | None,
) -> bool:
    if reply_prompt:
        missing_fields = _notice_block_missing_fields(reply_prompt)
        return _ensure_match_missing_reply_draft(
            db,
            customer_id,
            match,
            target,
            str(reply_prompt["content"]),
            missing_fields,
        )
    return _close_match_missing_reply_draft(
        db,
        customer_id,
        match.id,
        target,
        "匹配资料已补齐，当前只剩通知条件阻塞，自动关闭补资料草稿。",
    )
