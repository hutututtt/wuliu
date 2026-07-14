from typing import Any

from fastapi import HTTPException

from app.api.routes.admin_models import (
    MatchNoticeBatchSendResultItem,
    MatchNoticeSendItem,
)
from app.models import Customer, Message


def _match_notice_send_context_error_item(
    item: MatchNoticeSendItem,
    exc: HTTPException,
) -> MatchNoticeBatchSendResultItem:
    return MatchNoticeBatchSendResultItem(
        match_id=item.match_id,
        target=item.target,
        ok=False,
        error=str(exc.detail),
    )


def _match_notice_send_blocked_item(
    item: MatchNoticeSendItem,
    customer: Customer | None,
    block_reason: str | None,
) -> MatchNoticeBatchSendResultItem:
    return MatchNoticeBatchSendResultItem(
        match_id=item.match_id,
        target=item.target,
        ok=False,
        customer_id=customer.id if customer else None,
        error=block_reason or "资料不完整",
    )


def _match_notice_missing_customer_item(
    item: MatchNoticeSendItem,
) -> MatchNoticeBatchSendResultItem:
    return MatchNoticeBatchSendResultItem(
        match_id=item.match_id,
        target=item.target,
        ok=False,
        error="目标客户不存在",
    )


def _match_notice_wecom_failure_item(
    item: MatchNoticeSendItem,
    customer: Customer,
    error_detail: dict[str, Any],
    follow_up_id: int | None,
) -> MatchNoticeBatchSendResultItem:
    error_message = error_detail.get("message") or str(error_detail)
    return MatchNoticeBatchSendResultItem(
        match_id=item.match_id,
        target=item.target,
        ok=False,
        customer_id=customer.id,
        error=error_message,
        follow_up_id=follow_up_id,
    )


def _match_notice_success_item(
    item: MatchNoticeSendItem,
    customer: Customer,
    message: Message | None,
) -> MatchNoticeBatchSendResultItem:
    return MatchNoticeBatchSendResultItem(
        match_id=item.match_id,
        target=item.target,
        ok=True,
        customer_id=customer.id,
        message_id=message.id if message else None,
        external_msg_id=message.external_msg_id if message else None,
    )
