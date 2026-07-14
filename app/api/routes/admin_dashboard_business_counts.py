from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Driver, Vehicle


def _vehicle_status_count(db: Session, status: str) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(Driver)
            .join(Vehicle, Vehicle.driver_id == Driver.id)
            .where(Vehicle.status == status)
        )
        or 0
    )
