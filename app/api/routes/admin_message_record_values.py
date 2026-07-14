from typing import Any


def _parsed_value(record: dict[str, Any] | None, key: str) -> str:
    if not record:
        return ""
    value = record.get(key)
    if value in (None, "", 0):
        return ""
    return str(value)


def _record_route_fields(merged: dict[str, Any]) -> tuple[str, str, str]:
    route_from = (
        _parsed_value(merged, "from_city")
        or _parsed_value(merged, "current_city")
        or _parsed_value(merged, "from_address")
        or _parsed_value(merged, "current_address")
    )
    route_to = (
        _parsed_value(merged, "to_city")
        or _parsed_value(merged, "target_city")
        or _parsed_value(merged, "to_address")
        or _parsed_value(merged, "target_address")
    )
    route = f"{route_from} -> {route_to}" if route_from and route_to else route_from or route_to
    return route_from, route_to, route
