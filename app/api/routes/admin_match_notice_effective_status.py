from typing import Any

from app.api.routes.admin_match_notice_status_basics import _match_notice_display_status
from app.api.routes.admin_match_notice_staleness import _match_notice_is_stale
from app.models import Cargo, Customer, Driver, MatchRecord


def _match_notice_effective_status(
    notice: dict[str, Any] | None,
    ready: bool,
    *,
    match: MatchRecord | None = None,
    cargo: Cargo | None = None,
    driver: Driver | None = None,
    cargo_customer: Customer | None = None,
    driver_customer: Customer | None = None,
    target: str | None = None,
) -> str:
    status_value = _match_notice_display_status(notice)
    if status_value == "failed":
        return "failed"
    if _match_notice_is_stale(
        notice,
        match=match,
        cargo=cargo,
        driver=driver,
        cargo_customer=cargo_customer,
        driver_customer=driver_customer,
        target=target,
    ):
        return "stale" if ready else "blocked"
    if not ready and status_value not in {"sent", "manual_sent"}:
        return "blocked"
    return status_value or "unnotified"
