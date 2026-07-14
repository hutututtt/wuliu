from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_match_read_items import (
    _match_read_items,
    _ordered_match_read_items,
    _python_filtered_match_items,
    _recommended_match_read_items,
)
from app.api.routes.admin_match_read_params import (
    _MatchListParams,
    _match_list_requires_python_filter,
)
from app.api.routes.admin_match_read_runtime import _match_list_runtime
from app.schemas.match import MatchRecordRead


def _match_list_read_items(
    db: Session,
    params: _MatchListParams,
    admin_attr: Callable[[str, Any], Any],
) -> list[MatchRecordRead]:
    runtime = _match_list_runtime(admin_attr)
    stmt = runtime.match_stmt(
        status_filter=params.status_filter,
        q=params.q,
        min_score=params.min_score,
    )
    requires_python_filter = _match_list_requires_python_filter(params)
    if not requires_python_filter:
        if params.sort == "recommended":
            return _recommended_match_read_items(
                db,
                stmt=stmt,
                status_filter=params.status_filter,
                q=params.q,
                min_score=params.min_score,
                limit=params.limit,
                sort=params.sort,
                runtime=runtime,
            )
        return _ordered_match_read_items(
            db,
            stmt=stmt,
            sort=params.sort,
            limit=params.limit,
            runtime=runtime,
        )
    matches = _python_filtered_match_items(
        db,
        stmt=stmt,
        status_filter=params.status_filter,
        q=params.q,
        notice=params.notice,
        risk=params.risk,
        geo_quality=params.geo_quality,
        time_status=params.time_status,
        action=params.action,
        limit=params.limit,
        runtime=runtime,
    )
    matches = runtime.sort_matches_for_dispatch(matches, params.sort)
    return _match_read_items(db, matches[: params.limit], runtime)
