from app.api.routes.admin_models import (
    MatchNoticeBatchManualMarkResult,
    MatchNoticeBatchManualMarkResultItem,
    MatchNoticeRead,
)


def _manual_notice_batch_counts(
    results: list[MatchNoticeBatchManualMarkResultItem],
) -> tuple[int, int]:
    marked = sum(1 for item in results if item.ok)
    failed = sum(1 for item in results if not item.ok)
    return marked, failed


def _manual_notice_batch_log_changes(
    results: list[MatchNoticeBatchManualMarkResultItem],
    *,
    marked: int,
    failed: int,
    note: str | None,
    closed_reply_failed_follow_ups: int,
) -> dict[str, object]:
    return {
        "marked": marked,
        "failed": failed,
        "items": [item.model_dump() for item in results],
        "note": (note or "").strip() or None,
        "closed_reply_failed_follow_ups": closed_reply_failed_follow_ups,
    }


def _manual_notice_batch_summary(*, marked: int, failed: int) -> str:
    return f"批量人工标记匹配通知：成功 {marked} 条，失败 {failed} 条"


def _manual_notice_batch_result(
    results: list[MatchNoticeBatchManualMarkResultItem],
    *,
    marked: int,
    failed: int,
) -> MatchNoticeBatchManualMarkResult:
    return MatchNoticeBatchManualMarkResult(
        marked=marked,
        failed=failed,
        results=results,
    )


def _manual_notice_log_changes(
    *,
    target: str,
    customer_id: int,
    note: str | None,
    closed_reply_failed_follow_ups: int,
) -> dict[str, object]:
    return {
        "target": target,
        "customer_id": customer_id,
        "note": (note or "").strip() or None,
        "closed_reply_failed_follow_ups": closed_reply_failed_follow_ups,
    }


def _manual_notice_summary(*, match_id: int, target: str) -> str:
    return f"人工标记匹配通知已发送：#{match_id} {target}"


def _manual_notice_read(
    *,
    target: str,
    customer_id: int,
    content: str,
) -> MatchNoticeRead:
    return MatchNoticeRead(target=target, customer_id=customer_id, content=content)
