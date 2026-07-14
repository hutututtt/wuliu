from fastapi import HTTPException

from app.api.routes.admin_models import (
    MatchNoticeBatchDraftResultItem,
    MatchNoticeSendItem,
)


def _match_notice_draft_context_error_item(
    item: MatchNoticeSendItem,
    exc: HTTPException,
) -> MatchNoticeBatchDraftResultItem:
    return MatchNoticeBatchDraftResultItem(
        match_id=item.match_id,
        target=item.target,
        ok=False,
        error=str(exc.detail),
    )


def _match_notice_draft_blocked_item(
    *,
    match_id: int,
    target: str,
    customer_id: int | None,
    block_reason: str | None,
) -> MatchNoticeBatchDraftResultItem:
    return MatchNoticeBatchDraftResultItem(
        match_id=match_id,
        target=target,
        ok=False,
        customer_id=customer_id,
        error=block_reason or "资料不完整",
    )


def _match_notice_draft_success_item(
    *,
    match_id: int,
    target: str,
    customer_id: int | None,
    content: str,
) -> MatchNoticeBatchDraftResultItem:
    return MatchNoticeBatchDraftResultItem(
        match_id=match_id,
        target=target,
        ok=True,
        customer_id=customer_id,
        content=content,
    )
