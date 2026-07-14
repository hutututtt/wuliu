import sys
from typing import Any

from app.api.routes.admin_match_notice_status import (
    _combined_notice_state,
    _match_notice_effective_status,
    _match_notice_failed,
)
from app.models import MatchRecord


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_notice_state_loaded(match: MatchRecord) -> str:
    notices = (match.details or {}).get("notices") or {}
    if not isinstance(notices, dict):
        notices = {}
    if any(
        _match_notice_failed(notice)
        for notice in notices.values()
        if isinstance(notice, dict)
    ):
        return "failed"
    cargo = match.cargo
    vehicle = match.vehicle
    driver = vehicle.driver if vehicle else None
    cargo_customer = cargo.customer if cargo and cargo.customer_id else None
    driver_customer = driver.customer if driver and driver.customer_id else None
    target_statuses: set[str] = set()
    for target, customer in (("cargo", cargo_customer), ("driver", driver_customer)):
        notice = notices.get(target)
        notice = notice if isinstance(notice, dict) else None
        ready, _ = _admin_attr("_match_notice_target_readiness", None)(
            match,
            cargo,
            vehicle,
            driver,
            customer,
            target,
        )
        target_statuses.add(
            _match_notice_effective_status(
                notice,
                ready,
                match=match,
                cargo=cargo,
                driver=driver,
                cargo_customer=cargo_customer,
                driver_customer=driver_customer,
                target=target,
            )
        )
    return _combined_notice_state(target_statuses)
