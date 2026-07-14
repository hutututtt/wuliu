from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_auto_advance_notice_items import _auto_advance_notice_draft_items
from app.api.routes.admin_match_actions import draft_match_notices as _draft_match_notices
from app.api.routes.admin_models import (
    MatchNoticeBatchDraftResultItem,
    MatchNoticeDraftRequest,
    SessionMissingReplyDraftItem,
    SessionMissingReplyDraftRequest,
)
from app.api.routes.admin_session_missing_replies import create_session_missing_reply_drafts


def _auto_advance_draft_notices(
    db: Session,
    *,
    match_limit: int,
    admin_attr: Callable[[str, Any], Any],
) -> list[MatchNoticeBatchDraftResultItem]:
    draft_items = _auto_advance_notice_draft_items(
        db,
        match_limit=match_limit,
        admin_attr=admin_attr,
    )
    if not draft_items:
        return []
    result = admin_attr("draft_match_notices", _draft_match_notices)(
        MatchNoticeDraftRequest(items=draft_items[: match_limit * 2]),
        db,
    )
    return result.results


def _auto_advance_draft_missing_replies(
    db: Session,
    *,
    session_limit: int,
    admin_attr: Callable[[str, Any], Any],
) -> list[SessionMissingReplyDraftItem]:
    result = admin_attr(
        "create_session_missing_reply_drafts", create_session_missing_reply_drafts
    )(
        SessionMissingReplyDraftRequest(limit=session_limit),
        db,
    )
    return result.results
