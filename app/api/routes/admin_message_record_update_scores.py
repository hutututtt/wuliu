from typing import Any

from app.api.routes.admin_message_record_value_matchers import (
    _number_matches_state,
    _parsed_matches_state,
)

_TEXT_UPDATE_SCORE_FIELDS = (
    ("from_city", ("from_city", "current_city"), False),
    ("from_address", ("from_address", "current_address"), False),
    ("to_city", ("to_city", "target_city"), True),
    ("to_address", ("to_address", "target_address"), False),
    ("goods_name", ("goods_name",), True),
    ("plate_number", ("plate_number",), True),
    ("truck_type", ("truck_type",), False),
    ("truck_length", ("truck_length",), False),
)

_NUMBER_UPDATE_SCORE_FIELDS = (
    ("weight_ton", ("weight_ton",), False),
    ("capacity_ton", ("capacity_ton", "weight_ton"), False),
    ("volume_cbm", ("volume_cbm",), False),
)


def _message_update_text_score(
    parsed: dict[str, Any],
    state: dict[str, Any],
) -> tuple[int, int]:
    score = 0
    strong_score = 0
    for parsed_key, state_keys, strong in _TEXT_UPDATE_SCORE_FIELDS:
        if _parsed_matches_state(parsed.get(parsed_key), state, state_keys):
            score += 1
            if strong:
                strong_score += 1
    return score, strong_score


def _message_update_number_score(
    parsed: dict[str, Any],
    state: dict[str, Any],
) -> tuple[int, int]:
    score = 0
    strong_score = 0
    for parsed_key, state_keys, strong in _NUMBER_UPDATE_SCORE_FIELDS:
        if _number_matches_state(parsed.get(parsed_key), state, state_keys):
            score += 1
            if strong:
                strong_score += 1
    return score, strong_score
