import sys
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_constants import ACTIVE_CARGO_STATUSES
from app.models import MatchRecord


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _notice_queue_summary(
    db: Session,
    matches: list[MatchRecord] | None = None,
) -> dict[str, dict[str, int]]:
    summary = {
        "total": {"drafted": 0, "blocked": 0, "unnotified": 0, "sent": 0, "failed": 0},
        "cargo": {"drafted": 0, "blocked": 0, "unnotified": 0, "sent": 0, "failed": 0},
        "driver": {"drafted": 0, "blocked": 0, "unnotified": 0, "sent": 0, "failed": 0},
    }
    if matches is None:
        matches = _admin_attr("_recent_match_sample", lambda _db, _statuses: [])(
            db, ["recommended"]
        )
    match_notice_target_readiness = _admin_attr(
        "_match_notice_target_readiness", lambda *_args, **_kwargs: (False, None)
    )
    match_notice_effective_status = _admin_attr(
        "_match_notice_effective_status",
        lambda _notice, ready, **_kwargs: "unnotified" if ready else "blocked",
    )
    for match in matches:
        cargo = match.cargo
        vehicle = match.vehicle
        driver = vehicle.driver if vehicle else None
        if cargo is None or driver is None:
            continue
        if cargo.status not in ACTIVE_CARGO_STATUSES:
            continue
        if match.status == "recommended" and vehicle.status != "available":
            continue
        cargo_customer = cargo.customer if cargo.customer_id else None
        driver_customer = driver.customer if driver.customer_id else None
        notices = (match.details or {}).get("notices") or {}
        for target, customer in (("cargo", cargo_customer), ("driver", driver_customer)):
            ready, _ = match_notice_target_readiness(
                match,
                cargo,
                vehicle,
                driver,
                customer,
                target,
                db=db,
            )
            notice = notices.get(target) if isinstance(notices, dict) else None
            notice = notice if isinstance(notice, dict) else None
            status_value = match_notice_effective_status(
                notice,
                ready,
                match=match,
                cargo=cargo,
                driver=driver,
                cargo_customer=cargo_customer,
                driver_customer=driver_customer,
                target=target,
            )
            if status_value == "stale":
                status_value = "unnotified"
            if status_value not in summary["total"]:
                continue
            summary["total"][status_value] += 1
            summary[target][status_value] += 1
    return summary
