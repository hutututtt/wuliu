from collections.abc import Callable
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_match_notice_action_context import (
    _match_notice_action_context,
    _match_notice_current_content,
)
from app.api.routes.admin_match_notice_draft_items import (
    _match_notice_draft_blocked_item,
    _match_notice_draft_context_error_item,
    _match_notice_draft_success_item,
)
from app.api.routes.admin_models import MatchNoticeBatchDraftResultItem, MatchNoticeSendItem
from app.api.routes.admin_notice_helpers import mark_match_notice as _mark_match_notice


def _draft_match_notice_item(
    db: Session,
    item: MatchNoticeSendItem,
    *,
    admin_attr: Callable[[str, Any], Any],
) -> MatchNoticeBatchDraftResultItem:
    try:
        context = _match_notice_action_context(db, item, admin_attr)
    except HTTPException as exc:
        return _match_notice_draft_context_error_item(item, exc)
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
        admin_attr("_sync_notice_block_follow_ups_for_match", None)(
            db,
            context.match,
            context.cargo,
            context.vehicle,
            context.driver,
            context.cargo_customer,
            context.driver_customer,
        )
        return _match_notice_draft_blocked_item(
            match_id=context.match.id,
            target=item.target,
            customer_id=context.customer_id,
            block_reason=block_reason,
        )
    content = _match_notice_current_content(
        target=item.target,
        cargo=context.cargo,
        driver=context.driver,
        match=context.match,
        cargo_customer=context.cargo_customer,
        driver_customer=context.driver_customer,
        admin_attr=admin_attr,
    )
    admin_attr("_mark_match_notice", _mark_match_notice)(
        db,
        context.match.id,
        item.target,
        "drafted",
        content,
    )
    return _match_notice_draft_success_item(
        match_id=context.match.id,
        target=item.target,
        customer_id=context.customer_id,
        content=content,
    )
