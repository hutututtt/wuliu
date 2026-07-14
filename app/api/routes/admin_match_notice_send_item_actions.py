from collections.abc import Callable
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_match_notice_action_context import (
    _match_notice_action_context,
)
from app.api.routes.admin_match_notice_send_content_actions import (
    _match_notice_send_content_or_error,
)
from app.api.routes.admin_match_notice_send_items import (
    _match_notice_missing_customer_item,
    _match_notice_send_blocked_item,
    _match_notice_send_context_error_item,
)
from app.api.routes.admin_match_notice_send_wecom_actions import (
    _send_match_notice_wecom_result,
)
from app.api.routes.admin_models import (
    MatchNoticeBatchSendResultItem,
    MatchNoticeSendItem,
)


async def _send_match_notice_item(
    db: Session,
    item: MatchNoticeSendItem,
    *,
    admin_attr: Callable[[str, Any], Any],
) -> MatchNoticeBatchSendResultItem:
    try:
        context = _match_notice_action_context(db, item, admin_attr)
    except HTTPException as exc:
        return _match_notice_send_context_error_item(item, exc)
    ready, block_reason = admin_attr("_match_notice_target_readiness", None)(
        context.match,
        context.cargo,
        context.vehicle,
        context.driver,
        context.customer,
        item.target,
        db=db,
        recheck_current_match=True,
    )
    if not ready:
        admin_attr("_sync_notice_block_follow_up_for_target", None)(
            db,
            context.match,
            context.cargo,
            context.driver,
            item.target,
            ready=False,
            block_reason=block_reason,
        )
        return _match_notice_send_blocked_item(item, context.customer, block_reason)
    content, error_item = _match_notice_send_content_or_error(
        db,
        item,
        context,
        admin_attr=admin_attr,
    )
    if error_item is not None:
        return error_item
    if context.customer is None:
        return _match_notice_missing_customer_item(item)
    return await _send_match_notice_wecom_result(
        db,
        item,
        context,
        content,
        admin_attr=admin_attr,
    )
