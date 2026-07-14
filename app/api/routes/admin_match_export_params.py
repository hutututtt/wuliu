from dataclasses import dataclass

from app.api.routes.admin_match_export_utils import _query_value


@dataclass(frozen=True)
class _MatchExportParams:
    status_filter: str | None
    notice: str | None
    risk: str | None
    geo_quality: str | None
    time_status: str | None
    action: str | None
    q: str | None
    min_score: float | None
    sort: str


def _match_export_params(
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
) -> _MatchExportParams:
    return _MatchExportParams(
        status_filter=_query_value(status_filter),
        notice=_query_value(notice),
        risk=_query_value(risk),
        geo_quality=_query_value(geo_quality),
        time_status=_query_value(time_status),
        action=_query_value(action),
        q=_query_value(q),
        min_score=_query_value(min_score),
        sort=_query_value(sort) or "recommended",
    )
