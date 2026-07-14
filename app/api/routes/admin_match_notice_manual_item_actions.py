from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_notice_manual_context import (
    _manual_notice_content_context,
    _manual_notice_target_customer_id,
)
from app.api.routes.admin_match_notice_manual_items import _manual_notice_meta
from app.api.routes.admin_match_notice_manual_precheck import _manual_notice_precheck_context
from app.api.routes.admin_match_notice_manual_results import (
    _manual_notice_log_changes,
    _manual_notice_summary,
)
from app.api.routes.admin_notice_helpers import mark_match_notice as _mark_match_notice
from app.api.routes.admin_utils import log_operation as _log_operation


def _mark_match_notice_manual_sent(
    db: Session,
    match_id: int,
    target: str,
    *,
    note: str | None,
) -> tuple[str, int, int]:
    context = _manual_notice_precheck_context(db, match_id, target)
    customer_id = _manual_notice_target_customer_id(
        target=target,
        cargo_customer=context.cargo_customer,
        driver_customer=context.driver_customer,
    )
    content, existing_content, current_content = _manual_notice_content_context(
        target=target,
        cargo=context.cargo,
        driver=context.driver,
        match=context.match,
        cargo_customer=context.cargo_customer,
        driver_customer=context.driver_customer,
        build_match_notice=_admin_attr("_build_match_notice", None),
    )
    note, meta = _manual_notice_meta(
        note=note,
        existing_content=existing_content,
        current_content=current_content,
    )
    _admin_attr("_mark_match_notice", _mark_match_notice)(
        db,
        context.match.id,
        target,
        "sent",
        content,
        meta=meta,
    )
    closed_reply_failed_follow_ups = _admin_attr(
        "_close_reply_failed_follow_ups", lambda *_args, **_kwargs: 0
    )(
        db,
        customer_id,
        match_id=context.match.id,
        notice_target=target,
    )
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="manual_notice_sent",
        entity_type="match",
        entity_id=context.match.id,
        summary=_manual_notice_summary(match_id=context.match.id, target=target),
        changes=_manual_notice_log_changes(
            target=target,
            customer_id=customer_id,
            note=note,
            closed_reply_failed_follow_ups=closed_reply_failed_follow_ups,
        ),
    )
    return content, customer_id, closed_reply_failed_follow_ups
