from app.api.routes.admin_match_read_params import _MatchListParams


def _match_list_requires_python_filter(params: _MatchListParams) -> bool:
    return any(
        value is not None
        for value in (
            params.notice,
            params.risk,
            params.geo_quality,
            params.time_status,
            params.action,
        )
    )
