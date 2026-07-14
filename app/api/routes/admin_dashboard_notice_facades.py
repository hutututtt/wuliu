from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_dashboard_analytics_helpers import _admin_attr
from app.models import Cargo, Customer, Driver, MatchRecord, Vehicle


def _match_notice_target_readiness_facade(
    match: MatchRecord,
    cargo: Cargo | None,
    vehicle: Vehicle | None,
    driver: Driver | None,
    customer: Customer | None,
    target: str,
    *,
    db: Session,
) -> tuple[bool, str | None]:
    default = lambda *_args, **_kwargs: (False, "notice readiness unavailable")
    return _admin_attr("_match_notice_target_readiness", default)(
        match,
        cargo,
        vehicle,
        driver,
        customer,
        target,
        db=db,
    )


def _match_notice_effective_status_facade(
    notice: dict[str, Any] | None,
    ready: bool,
    *,
    match: MatchRecord,
    cargo: Cargo | None,
    driver: Driver | None,
    cargo_customer: Customer | None,
    driver_customer: Customer | None,
    target: str,
) -> str:
    default = lambda _item, is_ready, **_kwargs: "unnotified" if is_ready else "blocked"
    return _admin_attr("_match_notice_effective_status", default)(
        notice,
        ready,
        match=match,
        cargo=cargo,
        driver=driver,
        cargo_customer=cargo_customer,
        driver_customer=driver_customer,
        target=target,
    )
