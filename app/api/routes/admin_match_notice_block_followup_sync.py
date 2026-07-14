from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_notice_precheck_helpers import (
    _notice_block_follow_up_customer_id,
    _notice_block_follow_up_should_close,
)
from app.api.routes.admin_match_notice_readiness_reasons import _notice_readiness
from app.models import Cargo, Customer, Driver, MatchRecord, Vehicle


def _sync_notice_block_follow_up_for_target(
    db: Session,
    match: MatchRecord,
    cargo: Cargo | None,
    driver: Driver | None,
    target: str,
    *,
    ready: bool,
    block_reason: str | None,
) -> bool:
    if target not in {"cargo", "driver"}:
        return False
    customer_id = _notice_block_follow_up_customer_id(cargo, driver, target)
    if _notice_block_follow_up_should_close(match, ready):
        return _admin_attr("_close_notice_block_follow_up", lambda *_args: False)(
            db, customer_id, match.id, target
        )
    return _admin_attr("_ensure_notice_block_follow_up", lambda *_args: False)(
        db, customer_id, match, target, block_reason
    )


def _sync_notice_block_follow_ups_for_match(
    db: Session,
    match: MatchRecord,
    cargo: Cargo | None,
    vehicle: Vehicle | None,
    driver: Driver | None,
    cargo_customer: Customer | None,
    driver_customer: Customer | None,
) -> bool:
    changed = False
    target_readiness = _admin_attr(
        "_match_notice_target_readiness",
        lambda _match, _cargo, _vehicle, _driver, customer, _target, **_kwargs: _notice_readiness(
            customer
        ),
    )
    for target, customer in (("cargo", cargo_customer), ("driver", driver_customer)):
        ready, block_reason = target_readiness(
            match,
            cargo,
            vehicle,
            driver,
            customer,
            target,
            db=db,
        )
        changed = _admin_attr(
            "_sync_notice_block_follow_up_for_target",
            _sync_notice_block_follow_up_for_target,
        )(
            db,
            match,
            cargo,
            driver,
            target,
            ready=ready,
            block_reason=block_reason,
        ) or changed
    return changed
