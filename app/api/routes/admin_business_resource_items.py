from sqlalchemy.orm import Session

from app.api.routes.admin_business_queries import _cargo_stmt, _driver_stmt
from app.models import Cargo, Driver


def _cargo_list_items(
    db: Session,
    *,
    q: str | None,
    status_filter: str | None,
    limit: int,
) -> list[Cargo]:
    stmt = _cargo_stmt(q=q, status_filter=status_filter)
    return list(db.scalars(stmt.order_by(Cargo.id.desc()).limit(limit)).all())


def _cargo_export_items(
    db: Session,
    *,
    q: str | None,
    status_filter: str | None,
) -> list[Cargo]:
    stmt = _cargo_stmt(q=q, status_filter=status_filter)
    return list(db.scalars(stmt.order_by(Cargo.id.asc())).all())


def _driver_list_items(
    db: Session,
    *,
    q: str | None,
    status_filter: str | None,
    limit: int,
) -> list[Driver]:
    stmt = _driver_stmt(q=q, status_filter=status_filter)
    return list(db.scalars(stmt.order_by(Driver.id.desc()).limit(limit)).all())


def _driver_export_items(
    db: Session,
    *,
    q: str | None,
    status_filter: str | None,
) -> list[Driver]:
    stmt = _driver_stmt(q=q, status_filter=status_filter)
    return list(db.scalars(stmt.order_by(Driver.id.asc())).all())
