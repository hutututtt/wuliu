import sys
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_match_notice_status import (
    _combined_notice_state,
    _match_notice_block_summary,
    _match_notice_display_status,
    _match_notice_effective_status,
    _match_notice_failed,
    _match_notice_has_auto_draft_guard,
    _match_notice_is_stale,
    _match_notice_status_prefilter,
    _match_risk_state,
)
from app.api.routes.admin_match_notice_loaded_state import _match_notice_state_loaded
from app.models import Cargo, Customer, MatchRecord, Vehicle


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_notice_state(match: MatchRecord, db: Session | None = None) -> str:
    notices = (match.details or {}).get("notices") or {}
    if any(
        _match_notice_failed(notice)
        for notice in notices.values()
        if isinstance(notice, dict)
    ):
        return "failed"
    if db is not None:
        cargo = db.get(Cargo, match.cargo_id)
        vehicle = db.get(Vehicle, match.vehicle_id)
        driver = vehicle.driver if vehicle else None
        cargo_customer = (
            db.get(Customer, cargo.customer_id) if cargo and cargo.customer_id else None
        )
        driver_customer = (
            db.get(Customer, driver.customer_id) if driver and driver.customer_id else None
        )
        cargo_ready, _ = _admin_attr("_match_notice_target_readiness", None)(
            match, cargo, vehicle, driver, cargo_customer, "cargo", db=db
        )
        driver_ready, _ = _admin_attr("_match_notice_target_readiness", None)(
            match, cargo, vehicle, driver, driver_customer, "driver", db=db
        )
        cargo_notice = notices.get("cargo") if isinstance(notices, dict) else None
        driver_notice = notices.get("driver") if isinstance(notices, dict) else None
        target_statuses = {
            _match_notice_effective_status(
                cargo_notice if isinstance(cargo_notice, dict) else None,
                cargo_ready,
                match=match,
                cargo=cargo,
                driver=driver,
                cargo_customer=cargo_customer,
                driver_customer=driver_customer,
                target="cargo",
            ),
            _match_notice_effective_status(
                driver_notice if isinstance(driver_notice, dict) else None,
                driver_ready,
                match=match,
                cargo=cargo,
                driver=driver,
                cargo_customer=cargo_customer,
                driver_customer=driver_customer,
                target="driver",
            ),
        }
        return _combined_notice_state(target_statuses)
    statuses = [
        notice.get("status") for notice in notices.values() if isinstance(notice, dict)
    ]
    delivered_statuses = {"sent", "manual_sent"}
    known_statuses = {str(status) for status in statuses if status}
    if known_statuses and known_statuses <= delivered_statuses:
        return "sent"
    if known_statuses & delivered_statuses:
        return "partial_sent"
    if "drafted" in statuses:
        return "drafted"
    return "unnotified"

