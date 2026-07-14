from datetime import datetime

from sqlalchemy.orm import Session

from app.api.routes.admin_dashboard_business_counts import _vehicle_status_count
from app.api.routes.admin_dashboard_model_counts import _dashboard_model_count
from app.models import BusinessSession, Cargo, Customer, Driver, FollowUp, MatchRecord, Message


def _dashboard_totals(db: Session, pending_replies: int) -> dict[str, int]:
    return {
        "customers": _dashboard_model_count(db, Customer),
        "messages": _dashboard_model_count(db, Message),
        "cargo": _dashboard_model_count(db, Cargo),
        "drivers": _dashboard_model_count(db, Driver),
        "matches": _dashboard_model_count(db, MatchRecord),
        "follow_ups": _dashboard_model_count(db, FollowUp),
        "pending_replies": pending_replies,
        "ready_sessions": _dashboard_model_count(
            db,
            BusinessSession,
            BusinessSession.status == "ready",
        ),
        "collecting_sessions": _dashboard_model_count(
            db,
            BusinessSession,
            BusinessSession.status == "collecting",
        ),
    }


def _dashboard_last_24h(db: Session, since: datetime) -> dict[str, int]:
    return {
        "customers": _dashboard_model_count(db, Customer, Customer.created_at >= since),
        "messages": _dashboard_model_count(db, Message, Message.created_at >= since),
    }


def _dashboard_status(
    db: Session,
    count_by_status,
    count_follow_ups_by_type,
) -> dict[str, dict[str, int]]:
    return {
        "cargo": count_by_status(db, Cargo),
        "drivers": count_by_status(db, Driver),
        "matches": count_by_status(db, MatchRecord),
        "follow_ups": count_by_status(db, FollowUp),
        "follow_up_types": count_follow_ups_by_type(db, status_value="open"),
    }


def _dashboard_business(db: Session) -> dict[str, int]:
    return {
        "confirmed_matches": _dashboard_model_count(
            db, MatchRecord, MatchRecord.status == "confirmed"
        ),
        "completed_matches": _dashboard_model_count(
            db, MatchRecord, MatchRecord.status == "completed"
        ),
        "completed_cargo": _dashboard_model_count(db, Cargo, Cargo.status == "completed"),
        "on_trip_drivers": _vehicle_status_count(db, "on_trip"),
        "available_drivers": _vehicle_status_count(db, "available"),
    }
