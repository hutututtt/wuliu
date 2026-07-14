from sqlalchemy.orm import Session

from app.api.routes.admin_customer_readers import customer_brief
from app.models import Cargo, Driver
from app.schemas.cargo import CargoRead
from app.schemas.driver import DriverRead


def cargo_read(db: Session, cargo: Cargo) -> CargoRead:
    name, phone = customer_brief(db, cargo.customer_id)
    data = CargoRead.model_validate(cargo).model_dump()
    data.update({"customer_name": name, "customer_phone": phone})
    return CargoRead(**data)


def cargo_read_rows(db: Session, cargo: list[Cargo]) -> list[CargoRead]:
    return [cargo_read(db, item) for item in cargo]


def driver_read(db: Session, driver: Driver) -> DriverRead:
    name, phone = customer_brief(db, driver.customer_id)
    data = DriverRead.model_validate(driver).model_dump()
    data.update({"customer_name": name, "customer_phone": phone})
    return DriverRead(**data)


def driver_read_rows(db: Session, drivers: list[Driver]) -> list[DriverRead]:
    return [driver_read(db, item) for item in drivers]
