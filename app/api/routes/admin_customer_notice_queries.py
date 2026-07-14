from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Cargo, Driver, MatchRecord, Vehicle

ACTIVE_NOTICE_MATCH_STATUSES = ("recommended", "confirmed")


def _notice_related_matches_for_customer(db: Session, customer_id: int) -> list[MatchRecord]:
    related_cargo_ids = select(Cargo.id).where(Cargo.customer_id == customer_id)
    related_driver_ids = select(Driver.id).where(Driver.customer_id == customer_id)
    related_vehicle_ids = select(Vehicle.id).where(Vehicle.driver_id.in_(related_driver_ids))
    return list(
        db.scalars(
            select(MatchRecord).where(
                MatchRecord.status.in_(ACTIVE_NOTICE_MATCH_STATUSES),
                or_(
                    MatchRecord.cargo_id.in_(related_cargo_ids),
                    MatchRecord.vehicle_id.in_(related_vehicle_ids),
                )
            )
        ).all()
    )
