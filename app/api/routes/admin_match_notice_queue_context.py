from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.api.routes.admin_constants import ACTIVE_CARGO_STATUSES
from app.models import Cargo, Customer, Driver, MatchRecord, Vehicle


@dataclass(frozen=True)
class _MatchNoticeQueueContext:
    cargo: Cargo
    vehicle: Vehicle
    driver: Driver
    cargo_customer: Customer | None
    driver_customer: Customer | None


def _match_notice_queue_context(
    db: Session,
    match: MatchRecord,
) -> _MatchNoticeQueueContext | None:
    cargo = match.cargo or db.get(Cargo, match.cargo_id)
    vehicle = match.vehicle or db.get(Vehicle, match.vehicle_id)
    driver = vehicle.driver if vehicle else None
    if cargo is None or vehicle is None or driver is None:
        return None
    return _MatchNoticeQueueContext(
        cargo=cargo,
        vehicle=vehicle,
        driver=driver,
        cargo_customer=cargo.customer if cargo.customer_id else None,
        driver_customer=driver.customer if driver.customer_id else None,
    )


def _match_notice_queue_context_available(
    match: MatchRecord,
    context: _MatchNoticeQueueContext,
) -> bool:
    if context.cargo.status not in ACTIVE_CARGO_STATUSES:
        return False
    if match.status == "recommended" and context.vehicle.status != "available":
        return False
    return True
