from typing import Any

from app.api.routes.admin_match_notice_effective_status import _match_notice_effective_status
from app.models import Cargo, Customer, Driver, MatchRecord


def _match_notice_has_auto_draft_guard(
    notice: dict[str, Any] | None,
    *,
    ready: bool = True,
    match: MatchRecord | None = None,
    cargo: Cargo | None = None,
    driver: Driver | None = None,
    cargo_customer: Customer | None = None,
    driver_customer: Customer | None = None,
    target: str | None = None,
) -> bool:
    status_value = _match_notice_effective_status(
        notice,
        ready,
        match=match,
        cargo=cargo,
        driver=driver,
        cargo_customer=cargo_customer,
        driver_customer=driver_customer,
        target=target,
    )
    return status_value in {"drafted", "sent", "manual_sent"}
