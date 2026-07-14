import sys
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Cargo, Driver, MatchRecord, Vehicle
from app.services.matching_service import close_match_terminal_follow_ups


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _close_match_follow_ups(db: Session, match_id: int) -> None:
    _admin_attr("close_match_terminal_follow_ups", close_match_terminal_follow_ups)(
        db, match_id
    )


def _close_match_cancellation_follow_ups(db: Session, match_id: int) -> None:
    _admin_attr("close_match_terminal_follow_ups", close_match_terminal_follow_ups)(
        db, match_id
    )


def _release_rejected_match_resources(
    db: Session,
    match: MatchRecord,
    cargo: Cargo | None = None,
    driver: Driver | None = None,
) -> None:
    cargo = cargo or db.get(Cargo, match.cargo_id)
    vehicle = match.vehicle or db.get(Vehicle, match.vehicle_id)
    driver = vehicle.driver if vehicle else None
    has_other_active_for_cargo = bool(
        db.scalar(
            select(MatchRecord.id)
            .where(
                MatchRecord.id != match.id,
                MatchRecord.cargo_id == match.cargo_id,
                MatchRecord.status.in_(["recommended", "confirmed"]),
            )
            .limit(1)
        )
    )
    has_other_confirmed_for_driver = bool(
        db.scalar(
            select(MatchRecord.id)
            .where(
                MatchRecord.id != match.id,
                MatchRecord.vehicle_id == match.vehicle_id,
                MatchRecord.status == "confirmed",
            )
            .limit(1)
        )
    )
    if cargo and cargo.status == "matched" and not has_other_active_for_cargo:
        cargo.status = "pending_match"
    if vehicle and vehicle.status == "on_trip" and not has_other_confirmed_for_driver:
        vehicle.status = "available"


def _validate_match_status_transition(previous_status: str, next_status: str) -> None:
    if previous_status == next_status:
        return
    allowed = {
        "recommended": {"confirmed", "rejected"},
        "confirmed": {"completed"},
    }
    if next_status in allowed.get(previous_status, set()):
        return
    raise HTTPException(
        status_code=409,
        detail=f"Match status cannot change from {previous_status} to {next_status}",
    )
