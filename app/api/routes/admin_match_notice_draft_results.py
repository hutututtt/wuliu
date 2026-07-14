from app.api.routes.admin_models import (
    MatchNoticeBatchDraftResult,
    MatchNoticeBatchDraftResultItem,
)


def _match_notice_draft_counts(
    results: list[MatchNoticeBatchDraftResultItem],
) -> tuple[int, int]:
    drafted = sum(1 for item in results if item.ok)
    failed = sum(1 for item in results if not item.ok)
    return drafted, failed


def _match_notice_draft_log_changes(
    results: list[MatchNoticeBatchDraftResultItem],
    *,
    drafted: int,
    failed: int,
) -> dict[str, object]:
    return {
        "drafted": drafted,
        "failed": failed,
        "items": [
            {
                "match_id": item.match_id,
                "target": item.target,
                "ok": item.ok,
                "customer_id": item.customer_id,
                "error": item.error,
            }
            for item in results
        ],
    }


def _match_notice_draft_summary(*, drafted: int, failed: int) -> str:
    return f"批量生成匹配通知草稿：成功 {drafted} 条，失败 {failed} 条"


def _match_notice_draft_result(
    results: list[MatchNoticeBatchDraftResultItem],
    *,
    drafted: int,
    failed: int,
) -> MatchNoticeBatchDraftResult:
    return MatchNoticeBatchDraftResult(drafted=drafted, failed=failed, results=results)


def _match_notice_empty_draft_result() -> MatchNoticeBatchDraftResult:
    return _match_notice_draft_result([], drafted=0, failed=0)


def _match_notice_auto_draft_summary(*, drafted: int, failed: int) -> str:
    return f"自动推进匹配通知草稿：成功 {drafted} 条，失败 {failed} 条"


def _match_notice_auto_draft_log_changes(
    *,
    target: str | None,
    limit: int,
    candidate_count: int,
    drafted: int,
    failed: int,
) -> dict[str, int | str | None]:
    return {
        "target": target,
        "limit": limit,
        "candidate_count": candidate_count,
        "drafted": drafted,
        "failed": failed,
    }
