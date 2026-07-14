from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_state_conflicts import _confirmed_match_conflict_records
from app.models import Cargo, Driver, MatchRecord, Vehicle
from app.services.matching_service import (
    MatchingService,
    close_match_notice_follow_ups,
    ensure_match_confirmed_follow_ups,
    mark_match_superseded,
)


def _apply_match_status_side_effects(
    db: Session,
    match: MatchRecord,
    cargo: Cargo | None,
    vehicle: Vehicle | None,
    driver: Driver | None,
    *,
    status_changed: bool,
    status_requested: bool,
) -> None:
    if not (status_changed or status_requested):
        return
    if match.status == "confirmed":
        if cargo:
            cargo.status = "matched"
        if driver:
            if vehicle:
                vehicle.status = "on_trip"
        _admin_attr("close_match_notice_follow_ups", close_match_notice_follow_ups)(
            db, match.id
        )
        _admin_attr("ensure_match_confirmed_follow_ups", ensure_match_confirmed_follow_ups)(
            db, match, cargo, vehicle
        )
        _admin_attr("MatchingService", MatchingService)(db).close_confirmed_transport_conflicts(
            cargo_id=match.cargo_id,
            vehicle_id=match.vehicle_id,
            preferred_match=match,
        )
        for record in _confirmed_match_conflict_records(db, match):
            _admin_attr("mark_match_superseded", mark_match_superseded)(
                record, f"已由匹配#{match.id}确认"
            )
    elif match.status == "completed":
        if cargo:
            cargo.status = "completed"
        if driver:
            if vehicle:
                vehicle.status = "available"
                vehicle.current_city = cargo.to_city if cargo and cargo.to_city else vehicle.current_city
                vehicle.current_address = (
                    cargo.to_address if cargo and cargo.to_address else vehicle.current_address
                )
                vehicle.target_city = None
                vehicle.target_address = None
        _admin_attr("_close_match_follow_ups", None)(db, match.id)
    elif match.status == "rejected":
        _admin_attr("_release_rejected_match_resources", None)(db, match, cargo, driver)
        _admin_attr("_close_match_follow_ups", None)(db, match.id)
