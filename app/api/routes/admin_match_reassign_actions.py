from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_reassign_helpers import (
    _match_reassign_details,
    _match_reassign_log_changes,
    _match_reassign_previous_state,
    _match_reassign_reason,
)
from app.api.routes.admin_match_state_results import _match_reassign_summary
from app.api.routes.admin_models import MatchReassignRequest
from app.api.routes.admin_utils import log_operation as _log_operation
from app.models import Cargo, MatchRecord, Vehicle
from app.schemas.match import MatchRecordRead
from app.services.matching_service import MatchingService, mark_match_superseded


def _reassign_match(
    match_id: int,
    payload: MatchReassignRequest | None,
    db: Session,
) -> MatchRecordRead:
    match = db.get(MatchRecord, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    if match.status != "confirmed":
        raise HTTPException(status_code=409, detail="Only confirmed matches can be reassigned")

    payload = payload or MatchReassignRequest()
    reason = _match_reassign_reason(payload.reason)
    cargo = db.get(Cargo, match.cargo_id)
    vehicle = db.get(Vehicle, match.vehicle_id)
    previous = _match_reassign_previous_state(match, cargo, vehicle)

    match.details = _match_reassign_details(
        match,
        reason=reason,
        driver_available=payload.driver_available,
    )
    _admin_attr("mark_match_superseded", mark_match_superseded)(
        match, f"人工改派：{reason}", closed_by="admin"
    )

    if cargo and cargo.status == "matched":
        cargo.status = "pending_match"
    if vehicle and vehicle.status == "on_trip":
        vehicle.status = "available" if payload.driver_available else "offline"
    _admin_attr("_close_match_follow_ups", None)(db, match.id)
    _admin_attr("_close_match_cancellation_follow_ups", None)(db, match.id)
    result = (
        _admin_attr("MatchingService", MatchingService)(db).match_cargo(
            match.cargo_id, commit=False
        )
        if cargo
        else {
            "created": 0,
            "updated": 0,
        }
    )
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="reassign",
        entity_type="match",
        entity_id=match.id,
        summary=_match_reassign_summary(match.id),
        changes=_match_reassign_log_changes(
            reason=reason,
            previous=previous,
            driver_available=payload.driver_available,
            rematch_result=result,
        ),
    )
    db.commit()
    db.refresh(match)
    return _admin_attr("_match_read", None)(db, match)
