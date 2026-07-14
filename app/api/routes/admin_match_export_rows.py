from typing import Any

from app.api.routes.admin_match_export_field_helpers import (
    _dispatch_advice,
    _joined_summary_list,
    _summary_action,
    _time_field,
    _time_verdict_label,
)
from app.api.routes.admin_match_export_headers import MATCH_EXPORT_HEADERS
from app.api.routes.admin_match_export_state_fields import _match_export_state_fields
from app.api.routes.admin_utils import json_cell as _json_cell
from app.models import MatchRecord


def _match_export_row(match: MatchRecord, item, db) -> list[Any]:
    risk_state, notice_state, notice_block_summary = _match_export_state_fields(match, item, db)
    action = _summary_action(item)
    dispatch_advice = _dispatch_advice(item)
    return [
        item.id,
        item.cargo_id,
        item.driver_id,
        item.cargo_customer_id,
        item.cargo_customer_name,
        item.cargo_customer_phone,
        item.driver_customer_id,
        item.driver_customer_name,
        item.driver_customer_phone,
        item.score,
        item.status,
        risk_state,
        notice_state,
        notice_block_summary,
        (item.match_summary or {}).get("text"),
        action.get("label"),
        action.get("detail"),
        dispatch_advice.get("summary"),
        _joined_summary_list(item, "strengths"),
        _joined_summary_list(item, "risks"),
        _joined_summary_list(item, "next_steps"),
        action.get("priority"),
        action.get("priority_reason"),
        (item.match_summary or {}).get("geo_quality_label"),
        "、".join((item.match_summary or {}).get("missing_geo_locations") or []),
        (item.match_summary or {}).get("geo_review_note"),
        _time_verdict_label((item.match_summary or {}).get("time_verdict")),
        (item.match_summary or {}).get("time_delta_hours"),
        _time_field(item, "cargo_load_time"),
        _time_field(item, "driver_available_time"),
        item.reason,
        _json_cell(item.details),
        item.created_at,
        item.updated_at,
    ]
