from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.models import Cargo, Customer, Driver, MatchRecord, Vehicle


@dataclass(frozen=True)
class _ManualNoticePrecheckContext:
    match: MatchRecord
    cargo: Cargo | None
    driver: Driver | None
    cargo_customer: Customer | None
    driver_customer: Customer | None
    vehicle: Vehicle | None


def _manual_notice_precheck_context(
    db: Session,
    match_id: int,
    target: str,
) -> _ManualNoticePrecheckContext:
    if target not in {"cargo", "driver"}:
        raise HTTPException(status_code=422, detail="Invalid notice target")
    match, cargo, driver, cargo_customer, driver_customer = _admin_attr(
        "_match_notice_context", None
    )(db, match_id)
    vehicle = db.get(_admin_attr("Vehicle", Vehicle), match.vehicle_id)
    business_ready, business_reason = _admin_attr("_match_business_notice_readiness", None)(
        match,
        cargo,
        vehicle,
        driver,
        db=db,
        recheck_current_match=True,
    )
    if not business_ready:
        _admin_attr("_sync_notice_block_follow_up_for_target", None)(
            db,
            match,
            cargo,
            driver,
            target,
            ready=False,
            block_reason=business_reason,
        )
        _admin_attr("_commit_if_precheck_changed", lambda _db: None)(db)
        raise HTTPException(
            status_code=409,
            detail=f"业务资料未收齐，不能标记已通知：{business_reason or '资料不完整'}",
        )
    return _ManualNoticePrecheckContext(
        match=match,
        cargo=cargo,
        driver=driver,
        cargo_customer=cargo_customer,
        driver_customer=driver_customer,
        vehicle=vehicle,
    )
