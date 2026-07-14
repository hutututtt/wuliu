from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_constants import ACTIVE_MATCH_STATUSES
from app.api.routes.admin_match_list_filters import (
    _active_match_readable,
    _filter_match_candidates,
)
from app.api.routes.admin_match_read_runtime import _MatchListRuntime
from app.models import MatchRecord


def _python_filtered_match_items(
    db: Session,
    *,
    stmt,
    status_filter: str | None,
    q: str | None,
    notice: str | None,
    risk: str | None,
    geo_quality: str | None,
    time_status: str | None,
    action: str | None,
    limit: int,
    runtime: _MatchListRuntime,
) -> list[MatchRecord]:
    matches: list[MatchRecord] = []
    scanned = 0
    max_scan = min(max(limit * 40, 2000), 10000)
    batch_size = max(limit * 4, 200)
    last_id: int | None = None
    while scanned < max_scan and len(matches) < limit:
        if not q and status_filter in (None, "active"):
            batch_stmt = (
                select(MatchRecord)
                .options(*runtime.match_eager_load_options())
                .where(MatchRecord.status.in_(ACTIVE_MATCH_STATUSES))
                .order_by(MatchRecord.id.desc())
            )
        else:
            batch_stmt = stmt.options(*runtime.match_eager_load_options()).order_by(MatchRecord.id.desc())
        if last_id is not None:
            batch_stmt = batch_stmt.where(MatchRecord.id < last_id)
        batch = list(
            db.scalars(batch_stmt.limit(min(batch_size, max_scan - scanned))).all()
        )
        if not batch:
            break
        scanned += len(batch)
        last_id = batch[-1].id
        candidates = batch
        if status_filter in (None, "active"):
            candidates = [
                item
                for item in candidates
                if _active_match_readable(item)
            ]
        candidates = _filter_match_candidates(
            candidates,
            notice=notice,
            risk=risk,
            geo_quality=geo_quality,
            time_status=time_status,
            action=action,
        )
        matches.extend(candidates)
    return matches
