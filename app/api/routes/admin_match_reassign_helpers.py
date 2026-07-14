from datetime import UTC, datetime

from app.models import Cargo, MatchRecord, Vehicle


def _match_reassign_reason(raw_reason: str | None) -> str:
    return (raw_reason or "").strip() or "人工改派"


def _match_reassign_details(
    match: MatchRecord,
    *,
    reason: str,
    driver_available: bool,
) -> dict:
    details = dict(match.details or {})
    reassignments = list(details.get("reassignments") or [])
    reassignments.append(
        {
            "reason": reason,
            "driver_available": driver_available,
            "reassigned_at": datetime.now(UTC).isoformat(),
        }
    )
    details["reassignments"] = reassignments
    return details


def _match_reassign_previous_state(
    match: MatchRecord,
    cargo: Cargo | None,
    vehicle: Vehicle | None,
) -> dict[str, str | None]:
    return {
        "match_status": match.status,
        "cargo_status": cargo.status if cargo else None,
        "driver_status": vehicle.status if vehicle else None,
        "vehicle_status": vehicle.status if vehicle else None,
    }


def _match_reassign_log_changes(
    *,
    reason: str,
    previous: dict[str, str | None],
    driver_available: bool,
    rematch_result: dict,
) -> dict[str, object]:
    return {
        "reason": reason,
        "previous": previous,
        "driver_available": driver_available,
        "rematch": rematch_result,
    }
