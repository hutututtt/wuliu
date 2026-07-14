from datetime import UTC, datetime

from fastapi import HTTPException

from app.api.routes.admin_models import (
    MatchNoticeBatchManualMarkResultItem,
    MatchNoticeSendItem,
)


def _manual_notice_batch_success_item(
    item: MatchNoticeSendItem,
    customer_id: int,
) -> MatchNoticeBatchManualMarkResultItem:
    return MatchNoticeBatchManualMarkResultItem(
        match_id=item.match_id,
        target=item.target,
        ok=True,
        customer_id=customer_id,
    )


def _manual_notice_batch_error_item(
    item: MatchNoticeSendItem,
    exc: HTTPException,
) -> MatchNoticeBatchManualMarkResultItem:
    return MatchNoticeBatchManualMarkResultItem(
        match_id=item.match_id,
        target=item.target,
        ok=False,
        error=str(exc.detail),
    )


def _manual_notice_meta(
    *,
    note: str | None,
    existing_content: str,
    current_content: str,
) -> tuple[str, dict[str, object]]:
    note = (note or "").strip()
    meta: dict[str, object] = {
        "manual": True,
        "manual_note": note or None,
        "manual_sent_at": datetime.now(UTC).isoformat(),
    }
    if existing_content and current_content and current_content != existing_content:
        meta.update(
            {
                "refreshed_before_manual_sent": True,
                "refreshed_at": datetime.now(UTC).isoformat(),
            }
        )
    return note, meta
