from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import Cargo, Customer, Driver, MatchRecord, Vehicle


@dataclass(frozen=True)
class _MatchReadContext:
    cargo: Cargo | None
    vehicle: Vehicle | None
    driver: Driver | None
    cargo_customer: Customer | None
    driver_customer: Customer | None


def _match_read_context(db: Session, match: MatchRecord) -> _MatchReadContext:
    cargo = db.get(Cargo, match.cargo_id)
    vehicle = db.get(Vehicle, match.vehicle_id)
    driver = vehicle.driver if vehicle else None
    cargo_customer = db.get(Customer, cargo.customer_id) if cargo and cargo.customer_id else None
    driver_customer = (
        db.get(Customer, driver.customer_id) if driver and driver.customer_id else None
    )
    return _MatchReadContext(
        cargo=cargo,
        vehicle=vehicle,
        driver=driver,
        cargo_customer=cargo_customer,
        driver_customer=driver_customer,
    )


def _match_read_customer_fields(
    context: _MatchReadContext,
) -> dict[str, object]:
    return {
        "cargo_customer_id": context.cargo.customer_id if context.cargo else None,
        "cargo_customer_name": context.cargo_customer.name if context.cargo_customer else None,
        "cargo_customer_phone": context.cargo_customer.phone if context.cargo_customer else None,
        "driver_customer_id": context.driver.customer_id if context.driver else None,
        "driver_customer_name": (
            context.driver_customer.name if context.driver_customer else None
        ),
        "driver_customer_phone": (
            context.driver_customer.phone if context.driver_customer else None
        ),
    }
