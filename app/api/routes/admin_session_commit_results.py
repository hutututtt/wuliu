from app.api.routes.admin_models import (
    SessionBatchCommitResult,
    SessionBatchCommitResultItem,
    SessionCommitRead,
)


def _session_batch_commit_counts(
    results: list[SessionBatchCommitResultItem],
) -> tuple[int, int]:
    committed = sum(1 for item in results if item.ok)
    failed = sum(1 for item in results if not item.ok)
    return committed, failed


def _session_batch_commit_log_changes(
    results: list[SessionBatchCommitResultItem],
    *,
    committed: int,
    failed: int,
) -> dict[str, object]:
    return {
        "committed": committed,
        "failed": failed,
        "items": [item.model_dump() for item in results],
    }


def _session_batch_commit_summary(*, committed: int, failed: int) -> str:
    return f"批量会话落单：成功 {committed} 条，失败 {failed} 条"


def _session_batch_commit_read(
    results: list[SessionBatchCommitResultItem],
    *,
    committed: int,
    failed: int,
) -> SessionBatchCommitResult:
    return SessionBatchCommitResult(
        committed=committed,
        failed=failed,
        results=results,
    )


def _session_commit_read(
    *,
    session_id: int,
    result: dict[str, object],
) -> SessionCommitRead:
    return SessionCommitRead(session_id=session_id, **result)


def _session_commit_summary(result: dict[str, object]) -> str:
    return f"会话落单：{result['entity_type']} #{result['entity_id']}"
