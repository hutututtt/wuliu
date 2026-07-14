from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_match_session_state import (
    _match_missing_reply_cargo_session_state,
    _match_missing_reply_driver_session_state,
)
from app.models import BusinessSession, Cargo, MatchRecord, Vehicle
from app.services.business_session_service import BusinessSessionService


def _seed_match_missing_reply_session(
    db: Session,
    *,
    customer_id: int,
    match_id: int | None,
    notice_target: str | None,
    last_message_id: int | None,
) -> int | None:
    if not match_id or notice_target not in {"cargo", "driver"}:
        return None
    match = db.get(MatchRecord, match_id)
    if match is None:
        return None
    cargo = db.get(Cargo, match.cargo_id)
    vehicle = db.get(Vehicle, match.vehicle_id)
    driver = vehicle.driver if vehicle else None
    if cargo is None or vehicle is None or driver is None:
        return None
    if notice_target == "cargo":
        if cargo.customer_id != customer_id:
            return None
        session_type = "cargo"
        state = _match_missing_reply_cargo_session_state(cargo)
    else:
        if driver.customer_id != customer_id:
            return None
        session_type = "driver"
        state = _match_missing_reply_driver_session_state(vehicle)
    state = {key: value for key, value in state.items() if value not in (None, "")}
    state["_match_missing_reply_match_id"] = match.id
    state["_match_missing_reply_target"] = notice_target
    sessions = db.scalars(
        select(BusinessSession)
        .where(
            BusinessSession.customer_id == customer_id,
            BusinessSession.session_type == session_type,
            BusinessSession.status.in_(["collecting", "ready"]),
        )
        .order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
        .limit(20)
    ).all()
    session = next(
        (
            item
            for item in sessions
            if (item.state or {}).get("_match_missing_reply_match_id") == match.id
        ),
        None,
    )
    if session is None:
        session = BusinessSession(
            customer_id=customer_id,
            session_type=session_type,
            status="collecting",
            state={},
            last_message_id=last_message_id,
        )
        db.add(session)
        db.flush()
    merged_state = {**(session.state or {}), **state}
    session.state = merged_state
    session.status = BusinessSessionService._next_session_status(session_type, merged_state)
    session.last_message_id = last_message_id or session.last_message_id
    BusinessSessionService(db).sync_session_follow_ups(session, merged_state)
    db.flush()
    return session.id
