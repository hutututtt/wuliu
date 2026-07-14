from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_reassign_actions import _reassign_match
from app.api.routes.admin_match_state_results import _match_update_summary
from app.api.routes.admin_match_status_side_effects import _apply_match_status_side_effects
from app.api.routes.admin_match_update_inputs import (
    _match_status_change_flags,
    _match_update_data,
)
from app.api.routes.admin_models import MatchReassignRequest
from app.api.routes.admin_utils import change_set as _change_set
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db
from app.models import Cargo, MatchRecord, Vehicle
from app.schemas.match import MatchRecordRead, MatchRecordUpdate

router = APIRouter()


@router.patch("/matches/{match_id}", response_model=MatchRecordRead)
def update_match(
    match_id: int, payload: MatchRecordUpdate, db: Session = Depends(get_db)
) -> MatchRecordRead:
    match = db.get(MatchRecord, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    previous_status = match.status
    data = _match_update_data(payload, previous_status=previous_status)
    if "status" in data:
        _admin_attr("_validate_match_status_transition", None)(previous_status, data["status"])
    changes = _admin_attr("_change_set", _change_set)(match, data)
    for key, value in data.items():
        setattr(match, key, value)
    status_changed, status_requested = _match_status_change_flags(data, changes)
    cargo = db.get(Cargo, match.cargo_id)
    vehicle = db.get(Vehicle, match.vehicle_id)
    driver = vehicle.driver if vehicle else None
    _apply_match_status_side_effects(
        db,
        match,
        cargo,
        vehicle,
        driver,
        status_changed=status_changed,
        status_requested=status_requested,
    )
    if changes:
        _admin_attr("_log_operation", _log_operation)(
            db,
            action="update",
            entity_type="match",
            entity_id=match.id,
            summary=_match_update_summary(match_id=match.id, status=match.status),
            changes=changes,
        )
    db.commit()
    db.refresh(match)
    return _admin_attr("_match_read", None)(db, match)


@router.post("/matches/{match_id}/reassign", response_model=MatchRecordRead)
def reassign_match(
    match_id: int,
    payload: MatchReassignRequest | None = None,
    db: Session = Depends(get_db),
) -> MatchRecordRead:
    return _reassign_match(match_id, payload, db)
