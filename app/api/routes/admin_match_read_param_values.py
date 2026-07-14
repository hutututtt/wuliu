from app.api.routes.admin_match_export_utils import _query_value


def _match_param_value(value, default=None):
    return _query_value(value, default)


def _match_time_status_param(value) -> str | None:
    normalized = _match_param_value(value)
    return normalized if isinstance(normalized, str) else None


def _match_sort_param(value) -> str:
    return _match_param_value(value, "recommended") or "recommended"


def _match_limit_param(value) -> int:
    return int(_match_param_value(value, 300) or 300)
