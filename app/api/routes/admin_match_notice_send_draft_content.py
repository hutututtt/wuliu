from datetime import UTC, datetime
from typing import Any

from app.api.routes.admin_models import (
    MatchNoticeBatchSendResultItem,
    MatchNoticeSendItem,
)
from app.models import Customer, MatchRecord


def _match_notice_draft_content_or_error(
    item: MatchNoticeSendItem,
    match: MatchRecord,
    customer: Customer | None,
) -> tuple[str | None, MatchNoticeBatchSendResultItem | None]:
    notice = ((match.details or {}).get("notices") or {}).get(item.target)
    if not isinstance(notice, dict) or notice.get("status") != "drafted":
        return None, MatchNoticeBatchSendResultItem(
            match_id=item.match_id,
            target=item.target,
            ok=False,
            customer_id=customer.id if customer else None,
            error="通知草稿不存在或不是待发送状态",
        )
    content = str(notice.get("content") or "").strip()
    if not content:
        return None, MatchNoticeBatchSendResultItem(
            match_id=item.match_id,
            target=item.target,
            ok=False,
            customer_id=customer.id if customer else None,
            error="通知草稿内容为空",
        )
    return content, None


def _match_notice_refreshed_draft_content(
    content: str,
    current_content: str | None,
) -> tuple[str, bool]:
    if current_content and current_content != content:
        return current_content, True
    return content, False


def _match_notice_refreshed_draft_meta() -> dict[str, object]:
    return {
        "refreshed_before_send": True,
        "refreshed_at": datetime.now(UTC).isoformat(),
    }


def _match_notice_wecom_failure_meta(
    error_detail: dict[str, Any],
    follow_up_id: int | None,
) -> dict[str, object]:
    error_message = error_detail.get("message") or str(error_detail)
    return {
        "last_error": error_message,
        "last_error_code": error_detail.get("code"),
        "last_failed_at": datetime.now(UTC).isoformat(),
        "failure_follow_up_id": follow_up_id,
    }
