from app.api.routes.admin_models import (
    SessionReplyDraftBatchItem,
    SessionReplyDraftBatchRead,
    SessionReplyDraftRead,
)


def _session_reply_draft_counts(
    results: list[SessionReplyDraftBatchItem],
) -> tuple[int, int]:
    drafted = sum(1 for item in results if item.ok)
    failed = sum(1 for item in results if not item.ok)
    return drafted, failed


def _session_reply_draft_batch_read(
    results: list[SessionReplyDraftBatchItem],
    *,
    drafted: int,
    failed: int,
) -> SessionReplyDraftBatchRead:
    return SessionReplyDraftBatchRead(
        drafted=drafted,
        failed=failed,
        results=results,
    )


def _session_reply_draft_read(
    *,
    session_id: int,
    customer_id: int,
    content: str,
    missing_fields: list[str],
) -> SessionReplyDraftRead:
    return SessionReplyDraftRead(
        session_id=session_id,
        customer_id=customer_id,
        content=content,
        missing_fields=missing_fields,
    )
