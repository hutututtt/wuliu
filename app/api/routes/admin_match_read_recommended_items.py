from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_constants import ACTIVE_MATCH_STATUSES
from app.api.routes.admin_match_list_filters import _active_match_readable
from app.api.routes.admin_match_read_runtime import _MatchListRuntime
from app.models import MatchRecord


def _recommended_match_read_items(
    db: Session,
    *,
    stmt,
    status_filter: str | None,
    q: str | None,
    min_score: float | None,
    limit: int,
    sort: str,
    runtime: _MatchListRuntime,
) -> list:
    from app.api.routes.admin_match_read_items import _match_read_items

    scan_limit = min(max(limit * 20, 500), 5000)
    if status_filter in (None, "active") and not q and min_score is None:
        source_stmt = (
            select(MatchRecord)
            .options(*runtime.match_eager_load_options())
            .where(MatchRecord.status.in_(ACTIVE_MATCH_STATUSES))
            .order_by(MatchRecord.id.desc())
            .limit(scan_limit)
        )
    else:
        source_stmt = (
            stmt.options(*runtime.match_eager_load_options())
            .order_by(MatchRecord.id.desc())
            .limit(scan_limit)
        )
    matches = [
        item
        for item in db.scalars(source_stmt).all()
    ]
    if status_filter in (None, "active"):
        matches = [
            item
            for item in matches
            if _active_match_readable(item)
        ]
    matches = runtime.sort_matches_for_dispatch(matches, sort)[:limit]
    return _match_read_items(db, matches, runtime)
