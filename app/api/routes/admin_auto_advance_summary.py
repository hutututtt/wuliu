from dataclasses import dataclass

from app.api.routes.admin_models import (
    MatchNoticeBatchDraftResultItem,
    SessionBatchCommitResultItem,
    SessionMissingReplyDraftItem,
)


@dataclass(frozen=True)
class _AutoAdvanceSummary:
    committed: int
    failed_sessions: int
    drafted: int
    failed_notices: int
    drafted_missing: int
    updated_missing: int
    failed_missing: int


def _auto_advance_summary(
    *,
    session_results: list[SessionBatchCommitResultItem],
    notice_results: list[MatchNoticeBatchDraftResultItem],
    missing_reply_results: list[SessionMissingReplyDraftItem],
) -> _AutoAdvanceSummary:
    return _AutoAdvanceSummary(
        committed=sum(1 for item in session_results if item.ok),
        failed_sessions=sum(1 for item in session_results if not item.ok),
        drafted=sum(1 for item in notice_results if item.ok),
        failed_notices=sum(1 for item in notice_results if not item.ok),
        drafted_missing=sum(
            1 for item in missing_reply_results if item.ok and item.created
        ),
        updated_missing=sum(
            1 for item in missing_reply_results if item.ok and item.created is False
        ),
        failed_missing=sum(1 for item in missing_reply_results if not item.ok),
    )
