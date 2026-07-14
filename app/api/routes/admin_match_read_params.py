from dataclasses import dataclass

from app.api.routes.admin_match_read_param_values import (
    _match_limit_param,
    _match_param_value,
    _match_sort_param,
    _match_time_status_param,
)


@dataclass(frozen=True)
class _MatchListParams:
    status_filter: str | None
    notice: str | None
    risk: str | None
    geo_quality: str | None
    time_status: str | None
    action: str | None
    q: str | None
    min_score: float | None
    sort: str
    limit: int


def _match_list_params(
    *,
    status_filter,
    notice,
    risk,
    geo_quality,
    time_status,
    action,
    q,
    min_score,
    sort,
    limit,
) -> _MatchListParams:
    return _MatchListParams(
        status_filter=_match_param_value(status_filter),
        notice=_match_param_value(notice),
        risk=_match_param_value(risk),
        geo_quality=_match_param_value(geo_quality),
        time_status=_match_time_status_param(time_status),
        action=_match_param_value(action),
        q=_match_param_value(q),
        min_score=_match_param_value(min_score),
        sort=_match_sort_param(sort),
        limit=_match_limit_param(limit),
    )


def _match_list_requires_python_filter(params: _MatchListParams) -> bool:
    from app.api.routes.admin_match_read_filter_requirements import (
        _match_list_requires_python_filter as _impl,
    )

    return _impl(params)
