from sqlalchemy.orm import Session

from app.api.routes.admin_business_resource_items import (
    _cargo_export_items,
    _cargo_list_items,
    _driver_export_items,
    _driver_list_items,
)
from app.api.routes.admin_readers import (
    cargo_read_rows as _cargo_read_rows,
    driver_read_rows as _driver_read_rows,
)
from app.schemas.cargo import CargoRead
from app.schemas.driver import DriverRead


def _cargo_list_rows(
    db: Session,
    *,
    q: str | None,
    status_filter: str | None,
    limit: int,
) -> list[CargoRead]:
    return _cargo_read_rows(
        db,
        _cargo_list_items(db, q=q, status_filter=status_filter, limit=limit),
    )


def _driver_list_rows(
    db: Session,
    *,
    q: str | None,
    status_filter: str | None,
    limit: int,
) -> list[DriverRead]:
    return _driver_read_rows(
        db,
        _driver_list_items(db, q=q, status_filter=status_filter, limit=limit),
    )
