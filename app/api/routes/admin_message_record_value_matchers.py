from typing import Any


def _parsed_matches_state(
    parsed_value: Any,
    state: dict[str, Any],
    state_keys: tuple[str, ...],
) -> bool:
    parsed_text = _normalize_text(parsed_value)
    if not parsed_text:
        return False
    for key in state_keys:
        state_text = _normalize_text(state.get(key))
        if state_text and (parsed_text == state_text or parsed_text in state_text or state_text in parsed_text):
            return True
    return False


def _number_matches_state(
    parsed_value: Any,
    state: dict[str, Any],
    state_keys: tuple[str, ...],
) -> bool:
    parsed_number = _as_float(parsed_value)
    if parsed_number is None:
        return False
    for key in state_keys:
        state_number = _as_float(state.get(key))
        if state_number is not None and abs(parsed_number - state_number) < 0.01:
            return True
    return False


def _normalize_text(value: Any) -> str:
    if value in (None, "", 0):
        return ""
    return str(value).strip().lower().replace(" ", "")


def _as_float(value: Any) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _as_int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None
