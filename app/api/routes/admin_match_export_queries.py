from sqlalchemy.orm import Session

from app.api.routes.admin_match_export_filters import _filter_match_export_rows
from app.api.routes.admin_match_export_utils import _admin_attr
from app.models import MatchRecord


def _match_export_row_items(
    db: Session,
    *,
    status_filter: str | None,
    notice: str | None,
    risk: str | None,
    geo_quality: str | None,
    time_status: str | None,
    action: str | None,
    q: str | None,
    min_score: float | None,
    sort: str,
) -> list[tuple[MatchRecord, object]]:
    match_stmt = _admin_attr("_match_stmt", lambda **_kwargs: None)
    stmt = match_stmt(status_filter=status_filter, q=q, min_score=min_score)
    match_order_clause = _admin_attr("_match_order_clause", lambda _sort: (MatchRecord.id.desc(),))
    matches = list(db.scalars(stmt.order_by(*match_order_clause(sort))).all())
    matches = _filter_match_export_rows(
        db,
        matches,
        notice=notice,
        risk=risk,
        geo_quality=geo_quality,
        time_status=time_status,
        action=action,
    )
    matches = _admin_attr("_sort_matches_for_dispatch", lambda items, _sort: items)(matches, sort)
    match_read = _admin_attr("_match_read", lambda _session, item: item)
    return [(match, match_read(db, match)) for match in matches]
