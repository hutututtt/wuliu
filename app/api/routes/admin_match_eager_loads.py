from sqlalchemy.orm import selectinload

from app.models import Cargo, Driver, MatchRecord, Vehicle


def _match_eager_load_options():
    return (
        selectinload(MatchRecord.cargo).selectinload(Cargo.customer),
        selectinload(MatchRecord.vehicle)
        .selectinload(Vehicle.driver)
        .selectinload(Driver.customer),
    )
