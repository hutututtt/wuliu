from sqlalchemy.orm import Session

from app.api.routes.admin_dashboard_match_samples import (
    DASHBOARD_MATCH_SAMPLE_LIMIT,
    _recent_match_sample,
)
from app.api.routes.admin_dashboard_notice_facades import (
    _match_notice_effective_status_facade,
    _match_notice_target_readiness_facade,
)
from app.api.routes.admin_dashboard_notice_metric_statuses import (
    _dashboard_notice_metric_status,
    _dashboard_notice_status_counted,
)
from app.api.routes.admin_dashboard_notice_scope import _notice_target_items_for_match
from app.models import MatchRecord


def _notice_funnel_metrics(
    db: Session,
    recent_notice_matches: list[MatchRecord] | None = None,
) -> dict[str, int]:
    notice_total = 0
    notice_sent = 0
    notice_replied = 0
    if recent_notice_matches is None:
        recent_notice_matches = _recent_match_sample(
            db,
            ["recommended", "confirmed"],
        )
    for match in recent_notice_matches:
        cargo = match.cargo
        vehicle = match.vehicle
        driver = vehicle.driver if vehicle else None
        cargo_customer = cargo.customer if cargo and cargo.customer_id else None
        driver_customer = driver.customer if driver and driver.customer_id else None
        notices = ((match.details or {}).get("notices") or {})
        if not isinstance(notices, dict):
            notices = {}
        for target, notice in _notice_target_items_for_match(
            match,
            cargo,
            vehicle,
            driver,
            notices,
        ):
            customer = cargo_customer if target == "cargo" else driver_customer
            ready, _ = _match_notice_target_readiness_facade(
                match,
                cargo,
                vehicle,
                driver,
                customer,
                str(target),
                db=db,
            )
            status_value = _match_notice_effective_status_facade(
                notice,
                ready,
                match=match,
                cargo=cargo,
                driver=driver,
                cargo_customer=cargo_customer,
                driver_customer=driver_customer,
                target=str(target),
            )
            status_value = _dashboard_notice_metric_status(status_value)
            if _dashboard_notice_status_counted(status_value):
                notice_total += 1
            if status_value in {"sent", "manual_sent"}:
                notice_sent += 1
            if notice and (notice.get("replied_at") or notice.get("reply") or notice.get("response")):
                notice_replied += 1
    return {
        "notice_total": notice_total,
        "notice_sent": notice_sent,
        "notice_replied": notice_replied,
    }
