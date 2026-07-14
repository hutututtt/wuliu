from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Cargo, Driver, MatchRecord, Vehicle


def _customer_match_predicate(customer_id: int):
    related_cargo_ids = select(Cargo.id).where(Cargo.customer_id == customer_id)
    related_driver_ids = select(Driver.id).where(Driver.customer_id == customer_id)
    related_vehicle_ids = select(Vehicle.id).where(Vehicle.driver_id.in_(related_driver_ids))
    return or_(
        MatchRecord.cargo_id.in_(related_cargo_ids),
        MatchRecord.vehicle_id.in_(related_vehicle_ids),
    )


def _customer_related_matches(db: Session, customer_id: int) -> list[MatchRecord]:
    return list(
        db.scalars(
            select(MatchRecord).where(_customer_match_predicate(customer_id))
        ).all()
    )


def _customer_recent_matches(db: Session, customer_id: int) -> list[MatchRecord]:
    return list(
        db.scalars(
            select(MatchRecord)
            .where(_customer_match_predicate(customer_id))
            .order_by(MatchRecord.updated_at.desc(), MatchRecord.id.desc())
            .limit(6)
        ).all()
    )
