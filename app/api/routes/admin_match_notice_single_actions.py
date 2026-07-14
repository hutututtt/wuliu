from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_notice_action_results import (
    _draft_notice_log_changes,
    _draft_notice_summary,
    _match_notice_read,
)
from app.api.routes.admin_notice_helpers import mark_match_notice as _mark_match_notice
from app.api.routes.admin_models import MatchNoticeRead
from app.api.routes.admin_utils import log_operation as _log_operation
from app.models import Vehicle


def _draft_single_match_notice(
    match_id: int,
    target: str,
    db: Session,
) -> MatchNoticeRead:
    match, cargo, driver, cargo_customer, driver_customer = _admin_attr(
        "_match_notice_context", None
    )(db, match_id)
    target_customer = cargo_customer if target == "cargo" else driver_customer
    customer_id = target_customer.id if target_customer else None
    if not customer_id:
        raise HTTPException(status_code=400, detail="Target customer is missing")
    notice_ready, block_reason = _admin_attr("_match_notice_target_readiness", None)(
        match,
        cargo,
        db.get(Vehicle, match.vehicle_id),
        driver,
        target_customer,
        target,
        db=db,
        recheck_current_match=True,
    )
    if not notice_ready:
        raise HTTPException(
            status_code=409,
            detail=f"目标客户暂不能发送企微通知：{block_reason or '资料不完整'}",
        )
    content = _admin_attr("_build_match_notice", None)(
        target,
        cargo,
        driver,
        match,
        cargo_customer,
        driver_customer,
    )
    _admin_attr("_mark_match_notice", _mark_match_notice)(
        db,
        match.id,
        target,
        "drafted",
        content,
    )
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="draft_notice",
        entity_type="match",
        entity_id=match.id,
        summary=_draft_notice_summary(match_id=match.id, target=target),
        changes=_draft_notice_log_changes(target=target),
    )
    db.commit()
    return _match_notice_read(target=target, customer_id=customer_id, content=content)
