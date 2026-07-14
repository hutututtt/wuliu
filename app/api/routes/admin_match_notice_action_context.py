from dataclasses import dataclass
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.api.routes.admin_models import MatchNoticeSendItem
from app.models import Cargo, Customer, Driver, MatchRecord, Vehicle


@dataclass(frozen=True)
class _MatchNoticeActionContext:
    match: MatchRecord
    cargo: Cargo | None
    driver: Driver | None
    cargo_customer: Customer | None
    driver_customer: Customer | None
    customer: Customer | None
    customer_id: int | None
    vehicle: Vehicle | None


def _match_notice_target_customer(
    target: str,
    cargo_customer: Customer | None,
    driver_customer: Customer | None,
) -> Customer | None:
    return cargo_customer if target == "cargo" else driver_customer


def _match_notice_target_customer_id(customer: Customer | None) -> int | None:
    return customer.id if customer else None


def _match_notice_bound_vehicle(
    db: Session,
    match: MatchRecord,
    admin_attr: Callable[[str, Any], Any],
) -> Vehicle | None:
    return db.get(admin_attr("Vehicle", Vehicle), match.vehicle_id)


def _match_notice_action_context(
    db: Session,
    item: MatchNoticeSendItem,
    admin_attr: Callable[[str, Any], Any],
) -> _MatchNoticeActionContext:
    match, cargo, driver, cargo_customer, driver_customer = admin_attr(
        "_match_notice_context", None
    )(db, item.match_id)
    customer = _match_notice_target_customer(
        item.target,
        cargo_customer,
        driver_customer,
    )
    return _MatchNoticeActionContext(
        match=match,
        cargo=cargo,
        driver=driver,
        cargo_customer=cargo_customer,
        driver_customer=driver_customer,
        customer=customer,
        customer_id=_match_notice_target_customer_id(customer),
        vehicle=_match_notice_bound_vehicle(db, match, admin_attr),
    )


def _match_notice_current_content(
    *,
    target: str,
    cargo: Cargo | None,
    driver: Driver | None,
    match: MatchRecord,
    cargo_customer: Customer | None,
    driver_customer: Customer | None,
    admin_attr: Callable[[str, Any], Any],
) -> str:
    return admin_attr("_build_match_notice", None)(
        target,
        cargo,
        driver,
        match,
        cargo_customer,
        driver_customer,
    )
