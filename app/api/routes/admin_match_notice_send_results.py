from app.api.routes.admin_models import (
    MatchNoticeBatchSendResult,
    MatchNoticeBatchSendResultItem,
)


def _match_notice_send_counts(
    results: list[MatchNoticeBatchSendResultItem],
) -> tuple[int, int]:
    sent = sum(1 for item in results if item.ok)
    failed = sum(1 for item in results if not item.ok)
    return sent, failed


def _match_notice_send_log_changes(
    results: list[MatchNoticeBatchSendResultItem],
    *,
    sent: int,
    failed: int,
) -> dict[str, object]:
    return {
        "sent": sent,
        "failed": failed,
        "items": [item.model_dump() for item in results],
    }


def _match_notice_send_summary(*, sent: int, failed: int) -> str:
    return f"批量发送匹配通知：成功 {sent} 条，失败 {failed} 条"


def _match_notice_send_result(
    results: list[MatchNoticeBatchSendResultItem],
    *,
    sent: int,
    failed: int,
) -> MatchNoticeBatchSendResult:
    return MatchNoticeBatchSendResult(sent=sent, failed=failed, results=results)
