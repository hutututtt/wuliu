from fastapi import HTTPException

from app.api.routes.admin_models import SessionBatchCommitResultItem, SessionCommitRead


def _session_batch_commit_success_item(
    result: SessionCommitRead,
) -> SessionBatchCommitResultItem:
    return SessionBatchCommitResultItem(
        session_id=result.session_id,
        ok=True,
        entity_type=result.entity_type,
        entity_id=result.entity_id,
        created=result.created,
    )


def _session_batch_commit_error_item(
    session_id: int,
    exc: HTTPException,
) -> SessionBatchCommitResultItem:
    return SessionBatchCommitResultItem(
        session_id=session_id,
        ok=False,
        error=str(exc.detail),
    )
