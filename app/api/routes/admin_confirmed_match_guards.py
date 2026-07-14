from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Cargo, Driver, MatchRecord, Vehicle


def _active_confirmed_match_for_cargo(db: Session, cargo_id: int) -> MatchRecord | None:
    return db.scalar(
        select(MatchRecord)
        .where(MatchRecord.cargo_id == cargo_id, MatchRecord.status == "confirmed")
        .order_by(MatchRecord.id.desc())
        .limit(1)
    )


def _active_confirmed_match_for_driver(db: Session, driver_id: int) -> MatchRecord | None:
    vehicle_ids = select(Vehicle.id).where(Vehicle.driver_id == driver_id)
    return db.scalar(
        select(MatchRecord)
        .where(MatchRecord.vehicle_id.in_(vehicle_ids), MatchRecord.status == "confirmed")
        .order_by(MatchRecord.id.desc())
        .limit(1)
    )


def _validate_cargo_status_update(db: Session, cargo: Cargo, next_status: str | None) -> None:
    if not next_status or next_status == cargo.status:
        return
    if next_status not in {"closed", "completed"}:
        return
    match = _active_confirmed_match_for_cargo(db, cargo.id)
    if not match:
        return
    raise HTTPException(
        status_code=409,
        detail=(
            f"Cargo has confirmed match #{match.id}; complete or reject the match before "
            f"changing cargo status to {next_status}"
        ),
    )


def _validate_driver_status_update(
    db: Session, driver: Driver, next_status: str | None
) -> None:
    if not next_status or next_status == driver.status:
        return
    if next_status not in {"offline"}:
        return
    match = _active_confirmed_match_for_driver(db, driver.id)
    if not match:
        return
    raise HTTPException(
        status_code=409,
        detail=(
            f"Driver has confirmed match #{match.id}; complete or reject the match before "
            f"changing vehicle status to {next_status}"
        ),
    )
