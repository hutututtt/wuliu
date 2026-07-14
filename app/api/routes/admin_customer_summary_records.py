from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.api.routes.admin_customer_summary_queries import (
    _customer_cargo_items,
    _customer_drivers,
    _customer_recent_messages,
    _customer_related_matches,
    _customer_sessions,
)
from app.models import BusinessSession, Cargo, Driver, MatchRecord, Message


@dataclass(frozen=True)
class _CustomerSummaryRecords:
    recent_messages: list[Message]
    cargo_items: list[Cargo]
    drivers: list[Driver]
    sessions: list[BusinessSession]
    all_related_matches: list[MatchRecord]


def _customer_summary_records(db: Session, customer_id: int) -> _CustomerSummaryRecords:
    return _CustomerSummaryRecords(
        recent_messages=_customer_recent_messages(db, customer_id),
        cargo_items=_customer_cargo_items(db, customer_id),
        drivers=_customer_drivers(db, customer_id),
        sessions=_customer_sessions(db, customer_id),
        all_related_matches=_customer_related_matches(db, customer_id),
    )
