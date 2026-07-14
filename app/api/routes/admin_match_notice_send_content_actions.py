from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_match_notice_action_context import (
    _MatchNoticeActionContext,
    _match_notice_current_content,
)
from app.api.routes.admin_match_notice_send_items import (
    _match_notice_draft_content_or_error,
    _match_notice_refreshed_draft_content,
    _match_notice_refreshed_draft_meta,
)
from app.api.routes.admin_models import (
    MatchNoticeBatchSendResultItem,
    MatchNoticeSendItem,
)
from app.api.routes.admin_notice_helpers import mark_match_notice as _mark_match_notice


def _match_notice_send_content_or_error(
    db: Session,
    item: MatchNoticeSendItem,
    context: _MatchNoticeActionContext,
    *,
    admin_attr: Callable[[str, Any], Any],
) -> tuple[str | None, MatchNoticeBatchSendResultItem | None]:
    content, error_item = _match_notice_draft_content_or_error(
        item, context.match, context.customer
    )
    if error_item is not None:
        return None, error_item
    current_content = _match_notice_current_content(
        target=item.target,
        cargo=context.cargo,
        driver=context.driver,
        match=context.match,
        cargo_customer=context.cargo_customer,
        driver_customer=context.driver_customer,
        admin_attr=admin_attr,
    )
    content, refreshed = _match_notice_refreshed_draft_content(
        content,
        current_content,
    )
    if refreshed:
        admin_attr("_mark_match_notice", _mark_match_notice)(
            db,
            item.match_id,
            item.target,
            "drafted",
            content,
            meta=_match_notice_refreshed_draft_meta(),
        )
    return content, None
