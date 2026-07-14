from typing import Any


def _missing_geo_locations(
    pickup: dict[str, Any],
    destination: dict[str, Any],
    route_alignment: dict[str, Any],
) -> list[str]:
    candidates: list[str | None] = []
    if pickup.get("verdict") in {"missing", "unresolved"}:
        candidates.extend([pickup.get("cargo_location"), pickup.get("driver_location")])
    if destination.get("verdict") in {"missing", "unresolved", "cargo_missing", "driver_missing"}:
        candidates.extend(
            [destination.get("cargo_location"), destination.get("driver_location")]
        )
    if route_alignment.get("verdict") == "cargo_missing":
        candidates.extend([pickup.get("cargo_location"), destination.get("cargo_location")])
    if route_alignment.get("verdict") == "driver_missing":
        candidates.extend([pickup.get("driver_location"), destination.get("driver_location")])

    seen: set[str] = set()
    missing: list[str] = []
    for candidate in candidates:
        location = str(candidate or "").strip()
        if not location or location == "-" or location in seen:
            continue
        seen.add(location)
        missing.append(location)
    return missing
