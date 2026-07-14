from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.routes.admin_business_exports import (
    _cargo_export_columns,
    _cargo_export_rows,
)
from app.api.routes.admin_business_resource_reads import (
    _cargo_export_items,
    _cargo_list_rows,
)
from app.api.routes.admin_cargo_resource_mutations import (
    _create_cargo_resource,
    _update_cargo_resource,
)
from app.api.routes.admin_utils import (
    csv_response as _csv_response,
)
from app.db.session import get_db
from app.schemas.cargo import CargoCreate, CargoRead, CargoUpdate

router = APIRouter()


@router.post("/cargo", response_model=CargoRead, status_code=status.HTTP_201_CREATED)
def create_cargo(payload: CargoCreate, db: Session = Depends(get_db)) -> CargoRead:
    return _create_cargo_resource(payload, db)


@router.get("/cargo", response_model=list[CargoRead])
def list_cargo(
    q: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=300, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[CargoRead]:
    return _cargo_list_rows(db, q=q, status_filter=status_filter, limit=limit)


@router.get("/export/cargo")
def export_cargo(
    q: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> Response:
    cargo = _cargo_export_items(db, q=q, status_filter=status_filter)
    return _csv_response(
        "cargo.csv",
        _cargo_export_columns(),
        _cargo_export_rows(db, cargo),
    )


@router.patch("/cargo/{cargo_id}", response_model=CargoRead)
def update_cargo(cargo_id: int, payload: CargoUpdate, db: Session = Depends(get_db)) -> CargoRead:
    return _update_cargo_resource(cargo_id, payload, db)
