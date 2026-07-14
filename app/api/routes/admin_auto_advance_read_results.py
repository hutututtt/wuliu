from app.api.routes.admin_auto_advance_summary import _AutoAdvanceSummary
from app.api.routes.admin_models import (
    DispatchAutoAdvanceRead,
    MatchNoticeBatchDraftResultItem,
    SessionBatchCommitResultItem,
    SessionMissingReplyDraftItem,
)


def _auto_advance_read(
    summary: _AutoAdvanceSummary,
    *,
    match_result: dict[str, int],
    session_results: list[SessionBatchCommitResultItem],
    notice_results: list[MatchNoticeBatchDraftResultItem],
    missing_reply_results: list[SessionMissingReplyDraftItem],
) -> DispatchAutoAdvanceRead:
    return DispatchAutoAdvanceRead(
        committed_sessions=summary.committed,
        failed_sessions=summary.failed_sessions,
        match_created=int(match_result.get("created") or 0),
        match_updated=int(match_result.get("updated") or 0),
        drafted_notices=summary.drafted,
        failed_notices=summary.failed_notices,
        drafted_missing_replies=summary.drafted_missing,
        updated_missing_replies=summary.updated_missing,
        failed_missing_replies=summary.failed_missing,
        session_results=session_results,
        notice_results=notice_results,
        missing_reply_results=missing_reply_results,
    )
