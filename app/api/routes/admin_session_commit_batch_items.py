from collections.abc import Callable

from fastapi import HTTPException

from app.api.routes.admin_models import SessionBatchCommitResultItem, SessionCommitRead
from app.api.routes.admin_session_commit_items import (
    _session_batch_commit_error_item,
    _session_batch_commit_success_item,
)
from app.api.routes.admin_session_draft_selection import _unique_session_ids


def _session_batch_commit_result_items(
    session_ids: list[int],
    *,
    commit_session: Callable[[int], SessionCommitRead],
) -> list[SessionBatchCommitResultItem]:
    results: list[SessionBatchCommitResultItem] = []
    for session_id in _unique_session_ids(session_ids):
        try:
            result = commit_session(session_id)
            results.append(_session_batch_commit_success_item(result))
        except HTTPException as exc:
            results.append(_session_batch_commit_error_item(session_id, exc))
    return results
