from sqlalchemy import select

from app.api.routes.admin_constants import ACTIVE_CARGO_STATUSES
from app.models import Cargo, Driver, MatchRecord, Vehicle


def _active_cargo_stmt():
    return (
        select(Cargo)
        .where(Cargo.status.in_(ACTIVE_CARGO_STATUSES))
        .order_by(Cargo.updated_at.desc(), Cargo.id.desc())
        .limit(500)
    )


def _active_driver_stmt():
    return (
        select(Driver)
        .join(Vehicle, Vehicle.driver_id == Driver.id)
        .where(Vehicle.status == "available")
        .order_by(Driver.updated_at.desc(), Driver.id.desc())
        .limit(500)
    )


def _active_vehicle_stmt():
    return (
        select(Vehicle)
        .join(Driver, Vehicle.driver_id == Driver.id)
        .where(Vehicle.status == "available")
        .order_by(Vehicle.updated_at.desc(), Vehicle.id.desc())
        .limit(500)
    )


def _active_dispatch_match_stmt():
    return (
        select(MatchRecord)
        .where(MatchRecord.status.in_(["recommended", "confirmed"]))
        .order_by(MatchRecord.score.desc(), MatchRecord.updated_at.desc(), MatchRecord.id.desc())
        .limit(300)
    )
