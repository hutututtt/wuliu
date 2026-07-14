import sys
from typing import Any

from app.models import Cargo, Customer, Driver, MatchRecord, Vehicle


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_details_with_effective_notice_statuses(
    match: MatchRecord,
    cargo: Cargo | None,
    vehicle: Vehicle | None,
    driver: Driver | None,
    cargo_customer: Customer | None,
    driver_customer: Customer | None,
    readiness: dict[str, bool],
) -> dict[str, Any] | None:
    if not isinstance(match.details, dict):
        return match.details
    details = dict(match.details)
    notices = details.get("notices")
    if not isinstance(notices, dict):
        return details
    next_notices: dict[str, Any] = {}
    match_notice_effective_status = _admin_attr(
        "_match_notice_effective_status",
        lambda _notice, ready, **_kwargs: "unnotified" if ready else "blocked",
    )
    for target, raw_notice in notices.items():
        if not isinstance(raw_notice, dict):
            next_notices[target] = raw_notice
            continue
        notice = dict(raw_notice)
        effective_status = match_notice_effective_status(
            notice,
            bool(readiness.get(str(target), False)),
            match=match,
            cargo=cargo,
            driver=driver,
            cargo_customer=cargo_customer,
            driver_customer=driver_customer,
            target=str(target),
        )
        notice["effective_status"] = "unnotified" if effective_status == "stale" else effective_status
        notice["stale"] = effective_status == "stale"
        next_notices[target] = notice
    details["notices"] = next_notices
    return details
