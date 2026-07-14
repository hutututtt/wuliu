import sys
from typing import Any

from app.api.routes.admin_notice_helpers import (
    build_match_notice as _build_match_notice,
    legacy_match_notice_fingerprint as _legacy_match_notice_fingerprint,
    match_notice_fingerprint as _match_notice_fingerprint,
)
from app.models import Cargo, Customer, Driver, MatchRecord


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_notice_is_stale(
    notice: dict[str, Any] | None,
    *,
    match: MatchRecord | None,
    cargo: Cargo | None,
    driver: Driver | None,
    cargo_customer: Customer | None,
    driver_customer: Customer | None,
    target: str | None,
) -> bool:
    if not isinstance(notice, dict):
        return False
    if notice.get("status") not in {"drafted", "sent", "manual_sent"}:
        return False
    if not match or not cargo or not driver or target not in {"cargo", "driver"}:
        return False
    fingerprint = notice.get("content_fingerprint") or _admin_attr(
        "_legacy_match_notice_fingerprint", _legacy_match_notice_fingerprint
    )(notice.get("content"))
    if not fingerprint:
        return False
    current_content = _admin_attr("_build_match_notice", _build_match_notice)(
        target, cargo, driver, match, cargo_customer, driver_customer
    )
    current_fingerprint = _admin_attr(
        "_match_notice_fingerprint", _match_notice_fingerprint
    )(current_content)
    return bool(current_fingerprint and current_fingerprint != fingerprint)
