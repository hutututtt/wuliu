from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_auto_advance_results import (
    _auto_advance_log_changes,
    _auto_advance_log_summary,
    _auto_advance_read,
    _auto_advance_summary,
)
from app.api.routes.admin_models import (
    DispatchAutoAdvanceRead,
    MatchNoticeBatchDraftResultItem,
    SessionBatchCommitResultItem,
    SessionMissingReplyDraftItem,
)
from app.api.routes.admin_utils import log_operation as _log_operation


def _complete_auto_advance_dispatch(
    db: Session,
    *,
    session_results: list[SessionBatchCommitResultItem],
    notice_results: list[MatchNoticeBatchDraftResultItem],
    missing_reply_results: list[SessionMissingReplyDraftItem],
    match_result: dict[str, int],
    dedupe_before: dict[str, int],
    session_limit: int,
    match_limit: int,
    admin_attr: Callable[[str, Any], Any],
) -> DispatchAutoAdvanceRead:
    summary = _auto_advance_summary(
        session_results=session_results,
        notice_results=notice_results,
        missing_reply_results=missing_reply_results,
    )
    admin_attr("_log_operation", _log_operation)(
        db,
        action="auto_advance",
        entity_type="dispatch",
        entity_id=None,
        summary=_auto_advance_log_summary(summary, match_result),
        changes=_auto_advance_log_changes(
            summary,
            match_result=match_result,
            dedupe_before=dedupe_before,
            session_limit=session_limit,
            match_limit=match_limit,
        ),
    )
    db.commit()
    return _auto_advance_read(
        summary,
        match_result=match_result,
        session_results=session_results,
        notice_results=notice_results,
        missing_reply_results=missing_reply_results,
    )
