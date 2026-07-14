from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.routes.admin_business_exports import (
    _driver_export_columns,
    _driver_export_rows,
)
from app.api.routes.admin_business_resource_reads import (
    _driver_export_items,
    _driver_list_rows,
)
from app.api.routes.admin_driver_resource_mutations import (
    _create_driver_resource,
    _update_driver_resource,
)
from app.api.routes.admin_utils import (
    csv_response as _csv_response,
)
from app.db.session import get_db
from app.schemas.driver import DriverCreate, DriverRead, DriverUpdate

router = APIRouter()


@router.post("/drivers", response_model=DriverRead, status_code=status.HTTP_201_CREATED)
def create_driver(payload: DriverCreate, db: Session = Depends(get_db)) -> DriverRead:
    return _create_driver_resource(payload, db)


@router.get("/drivers", response_model=list[DriverRead])
def list_drivers(
    q: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=300, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[DriverRead]:
    return _driver_list_rows(db, q=q, status_filter=status_filter, limit=limit)


@router.get("/export/drivers")
def export_drivers(
    q: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> Response:
    drivers = _driver_export_items(db, q=q, status_filter=status_filter)
    return _csv_response(
        "drivers.csv",
        _driver_export_columns(),
        _driver_export_rows(db, drivers),
    )


@router.patch("/drivers/{driver_id}", response_model=DriverRead)
def update_driver(
    driver_id: int, payload: DriverUpdate, db: Session = Depends(get_db)
) -> DriverRead:
    return _update_driver_resource(driver_id, payload, db)
