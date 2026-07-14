from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_models import SessionBatchCommitResultItem
from app.api.routes.admin_session_commit_items import (
    _session_batch_commit_error_item,
    _session_batch_commit_success_item,
)
from app.api.routes.admin_session_commits import _commit_business_session


@dataclass(frozen=True)
class _AutoAdvanceCommitReadyResult:
    match_result: dict[str, int]
    session_results: list[SessionBatchCommitResultItem]


def _auto_advance_commit_ready_sessions(
    db: Session,
    *,
    session_limit: int,
    admin_attr: Callable[[str, Any], Any],
) -> _AutoAdvanceCommitReadyResult:
    session_results: list[SessionBatchCommitResultItem] = []
    match_result = {"created": 0, "updated": 0, "skipped": 0}
    ready_session_ids = admin_attr("_ready_business_session_ids", None)(db, session_limit)
    commit_business_session = admin_attr("_commit_business_session", _commit_business_session)
    for session_id in ready_session_ids:
        try:
            result = commit_business_session(db, session_id)
            session_results.append(_session_batch_commit_success_item(result))
            match_result["created"] += result.match_created
            match_result["updated"] += result.match_updated
        except HTTPException as exc:
            session_results.append(_session_batch_commit_error_item(session_id, exc))
    return _AutoAdvanceCommitReadyResult(
        match_result=match_result,
        session_results=session_results,
    )
