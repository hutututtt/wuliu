from typing import Any

from app.api.routes.admin_constants import ACTIVE_CARGO_STATUSES, ACTIVE_MATCH_STATUSES
from app.models import Cargo, Driver, MatchRecord, Vehicle


def _active_notice_scope(
    match: MatchRecord,
    cargo: Cargo | None,
    vehicle: Vehicle | None,
    driver: Driver | None,
) -> bool:
    return bool(
        match.status in ACTIVE_MATCH_STATUSES
        and cargo is not None
        and vehicle is not None
        and driver is not None
        and cargo.status in ACTIVE_CARGO_STATUSES
        and (match.status != "recommended" or vehicle.status == "available")
    )


def _notice_target_items_for_match(
    match: MatchRecord,
    cargo: Cargo | None,
    vehicle: Vehicle | None,
    driver: Driver | None,
    notices: dict[str, Any],
) -> list[tuple[str, dict[str, Any] | None]]:
    if _active_notice_scope(match, cargo, vehicle, driver):
        return [
            ("cargo", notices.get("cargo") if isinstance(notices.get("cargo"), dict) else None),
            ("driver", notices.get("driver") if isinstance(notices.get("driver"), dict) else None),
        ]
    return [
        (str(target), notice)
        for target, notice in notices.items()
        if target in {"cargo", "driver"} and isinstance(notice, dict)
    ]
