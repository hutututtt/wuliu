from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_notice_content import (
    build_match_notice,
    legacy_match_notice_fingerprint,
    match_notice_fingerprint,
)
from app.api.routes.admin_notice_queue_items import notice_queue_item
from app.models import Cargo, Customer, Driver, MatchRecord, Vehicle
from app.services.match_notices import mark_match_notice


def match_notice_context(
    db: Session, match_id: int
) -> tuple[MatchRecord, Cargo, Driver, Customer | None, Customer | None]:
    match = db.get(MatchRecord, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    if match.status in {"completed", "rejected", "superseded"}:
        raise HTTPException(
            status_code=409,
            detail="Match is final and cannot draft notices",
        )
    cargo = db.get(Cargo, match.cargo_id)
    vehicle = db.get(Vehicle, match.vehicle_id)
    driver = vehicle.driver if vehicle else None
    if cargo is None or driver is None:
        raise HTTPException(status_code=404, detail="Cargo or driver not found")
    cargo_customer = db.get(Customer, cargo.customer_id) if cargo.customer_id else None
    driver_customer = db.get(Customer, driver.customer_id) if driver.customer_id else None
    return match, cargo, driver, cargo_customer, driver_customer


__all__ = [
    "build_match_notice",
    "legacy_match_notice_fingerprint",
    "mark_match_notice",
    "match_notice_context",
    "match_notice_fingerprint",
    "notice_queue_item",
]
