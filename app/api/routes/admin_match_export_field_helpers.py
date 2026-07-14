from typing import Any

from app.api.routes.admin_match_export_utils import _admin_attr


def _time_verdict_label(value: Any) -> str:
    return _admin_attr("_time_verdict_label", lambda item: str(item or ""))(value)


def _time_field(item, key: str):
    return ((item.details or {}).get("time") or {}).get(key)


def _summary_action(item) -> dict:
    return ((item.match_summary or {}).get("action") or {})


def _dispatch_advice(item) -> dict:
    return ((item.match_summary or {}).get("dispatch_advice") or {})


def _joined_summary_list(item, summary_key: str) -> str:
    return "、".join(_dispatch_advice(item).get(summary_key) or [])
