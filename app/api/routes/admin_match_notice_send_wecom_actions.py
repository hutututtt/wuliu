from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_match_notice_action_context import _MatchNoticeActionContext
from app.api.routes.admin_match_notice_send_items import (
    _match_notice_success_item,
    _match_notice_wecom_failure_item,
    _match_notice_wecom_failure_meta,
)
from app.api.routes.admin_models import (
    MatchNoticeBatchSendResultItem,
    MatchNoticeSendItem,
)
from app.api.routes.admin_notice_helpers import mark_match_notice as _mark_match_notice


async def _send_match_notice_wecom_result(
    db: Session,
    item: MatchNoticeSendItem,
    context: _MatchNoticeActionContext,
    content: str,
    *,
    admin_attr: Callable[[str, Any], Any],
) -> MatchNoticeBatchSendResultItem:
    message, error_detail, follow_up_id = await admin_attr(
        "_send_wecom_text_for_customer", None
    )(
        db,
        context.customer,
        content,
        match_id=item.match_id,
        notice_target=item.target,
    )
    if error_detail:
        admin_attr("_mark_match_notice", _mark_match_notice)(
            db,
            item.match_id,
            item.target,
            "drafted",
            content,
            meta=_match_notice_wecom_failure_meta(error_detail, follow_up_id),
        )
        return _match_notice_wecom_failure_item(
            item,
            context.customer,
            error_detail,
            follow_up_id,
        )
    return _match_notice_success_item(item, context.customer, message)
