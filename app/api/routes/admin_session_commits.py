from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_models import (
    SessionBatchCommitRequest,
    SessionBatchCommitResult,
    SessionCommitRead,
)
from app.api.routes.admin_session_commit_batch_items import _session_batch_commit_result_items
from app.api.routes.admin_session_commit_results import (
    _session_batch_commit_counts,
    _session_batch_commit_log_changes,
    _session_batch_commit_read,
    _session_batch_commit_summary,
    _session_commit_read,
    _session_commit_summary,
)
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db
from app.models import BusinessSession
from app.services.business_session_service import BusinessSessionService

router = APIRouter()


def _commit_business_session(db: Session, session_id: int) -> SessionCommitRead:
    session = db.get(BusinessSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    try:
        result = _admin_attr("BusinessSessionService", BusinessSessionService)(db).commit_session(
            session
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail="Session is not ready or has already been committed",
        ) from exc
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="commit",
        entity_type="session",
        entity_id=session.id,
        summary=_session_commit_summary(result),
        changes=result,
    )
    return _session_commit_read(session_id=session.id, result=result)


@router.post("/sessions/commit-batch", response_model=SessionBatchCommitResult)
def commit_business_sessions(
    payload: SessionBatchCommitRequest,
    db: Session = Depends(get_db),
) -> SessionBatchCommitResult:
    commit_session = _admin_attr("_commit_business_session", _commit_business_session)
    results = _session_batch_commit_result_items(
        payload.session_ids,
        commit_session=lambda session_id: commit_session(db, session_id),
    )
    committed, failed = _session_batch_commit_counts(results)
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="commit_batch",
        entity_type="session",
        entity_id=None,
        summary=_session_batch_commit_summary(committed=committed, failed=failed),
        changes=_session_batch_commit_log_changes(
            results,
            committed=committed,
            failed=failed,
        ),
    )
    db.commit()
    return _session_batch_commit_read(
        results,
        committed=committed,
        failed=failed,
    )


@router.post("/sessions/{session_id}/commit", response_model=SessionCommitRead)
def commit_business_session(
    session_id: int,
    db: Session = Depends(get_db),
) -> SessionCommitRead:
    result = _admin_attr("_commit_business_session", _commit_business_session)(db, session_id)
    db.commit()
    return result
