from app.api.routes.admin_models import (
    SessionMissingReplyDraftItem,
    SessionMissingReplyDraftRead,
)


def _session_missing_reply_counts(
    results: list[SessionMissingReplyDraftItem],
) -> tuple[int, int, int]:
    drafted = sum(1 for item in results if item.ok and item.created)
    updated = sum(1 for item in results if item.ok and item.created is False)
    failed = sum(1 for item in results if not item.ok)
    return drafted, updated, failed


def _session_missing_reply_log_changes(
    results: list[SessionMissingReplyDraftItem],
    *,
    drafted: int,
    updated: int,
    failed: int,
) -> dict[str, object]:
    return {
        "drafted": drafted,
        "updated": updated,
        "failed": failed,
        "session_ids": [item.session_id for item in results],
    }


def _session_missing_reply_summary(*, drafted: int, updated: int, failed: int) -> str:
    return f"生成缺字段追问草稿：新增 {drafted} 条，更新 {updated} 条，失败 {failed} 条"


def _session_missing_reply_read(
    results: list[SessionMissingReplyDraftItem],
    *,
    drafted: int,
    updated: int,
    failed: int,
) -> SessionMissingReplyDraftRead:
    return SessionMissingReplyDraftRead(
        drafted=drafted,
        updated=updated,
        failed=failed,
        results=results,
    )
