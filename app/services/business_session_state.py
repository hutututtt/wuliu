import math
import re
from typing import Any


NUMERIC_STATE_FIELDS = {"weight_ton", "volume_cbm", "capacity_ton"}
ADDRESS_STATE_FIELDS = {"from_address", "to_address", "current_address", "target_address"}


def sanitize_numeric_state_fields(parsed: dict[str, Any]) -> dict[str, Any]:
    sanitized = dict(parsed or {})
    for field in NUMERIC_STATE_FIELDS:
        if field not in sanitized:
            continue
        number = coerce_positive_number(sanitized[field])
        if number is None:
            sanitized.pop(field, None)
        else:
            sanitized[field] = number

    batch_items = sanitized.get("batch_items")
    if isinstance(batch_items, list):
        sanitized_items: list[Any] = []
        for item in batch_items:
            if not isinstance(item, dict):
                sanitized_items.append(item)
                continue
            cleaned_item = sanitize_numeric_state_fields(
                {key: value for key, value in item.items() if key != "parsed_result"}
            )
            parsed_result = item.get("parsed_result")
            if isinstance(parsed_result, dict):
                cleaned_item["parsed_result"] = sanitize_numeric_state_fields(parsed_result)
            sanitized_items.append(cleaned_item)
        sanitized["batch_items"] = sanitized_items
    return sanitized


def coerce_positive_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        number = float(value)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        match = re.search(r"\d+(?:\.\d+)?", text)
        if not match:
            return None
        number = float(match.group(0))
        if any(unit in text for unit in ("千", "k", "K")) and number < 100:
            number *= 1000
        elif "万" in text and number < 100:
            number *= 10000
    else:
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return round(number, 2)
