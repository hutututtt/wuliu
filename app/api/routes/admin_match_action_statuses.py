import sys
from typing import Any

from app.api.routes.admin_constants import MATCH_ACTION_PRIORITIES
from app.models import MatchRecord


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_notice_target_statuses(
    match: MatchRecord,
    notices: dict[str, Any] | None = None,
) -> dict[str, str]:
    notices = notices if isinstance(notices, dict) else (match.details or {}).get("notices") or {}
    notices = notices if isinstance(notices, dict) else {}
    cargo = match.cargo
    vehicle = match.vehicle
    driver = vehicle.driver if vehicle else None
    cargo_customer = cargo.customer if cargo and cargo.customer_id else None
    driver_customer = driver.customer if driver and driver.customer_id else None
    statuses: dict[str, str] = {}
    match_notice_target_readiness = _admin_attr(
        "_match_notice_target_readiness", lambda *_args, **_kwargs: (False, None)
    )
    match_notice_effective_status = _admin_attr(
        "_match_notice_effective_status",
        lambda _notice, ready, **_kwargs: "unnotified" if ready else "blocked",
    )
    for target, customer in (("cargo", cargo_customer), ("driver", driver_customer)):
        notice = notices.get(target)
        notice = notice if isinstance(notice, dict) else None
        ready, _ = match_notice_target_readiness(
            match,
            cargo,
            vehicle,
            driver,
            customer,
            target,
        )
        statuses[target] = match_notice_effective_status(
            notice,
            ready,
            match=match,
            cargo=cargo,
            driver=driver,
            cargo_customer=cargo_customer,
            driver_customer=driver_customer,
            target=target,
        )
    return statuses


def _match_action_payload(action: dict[str, str]) -> dict[str, str | int]:
    key = str(action.get("key") or "candidate")
    priority, reason = MATCH_ACTION_PRIORITIES.get(
        key, MATCH_ACTION_PRIORITIES["candidate"]
    )
    return {
        **action,
        "priority": priority,
        "priority_reason": reason,
    }


def _match_auto_notice_ready(match: MatchRecord) -> bool:
    action = (_admin_attr("_match_summary", lambda _match: {})(match).get("action") or {})
    return str(action.get("key") or "") == "notify_now"
