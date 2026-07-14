from sqlalchemy.orm import Session

from app.api.routes.admin_match_read_runtime import _MatchListRuntime
from app.models import MatchRecord


def _ordered_match_read_items(
    db: Session,
    *,
    stmt,
    sort: str,
    limit: int,
    runtime: _MatchListRuntime,
) -> list:
    from app.api.routes.admin_match_read_items import _match_read_items

    order_clause = (
        (MatchRecord.id.desc(),)
        if sort == "newest"
        else runtime.match_order_clause(sort)
    )
    matches = [
        item
        for item in db.scalars(
            stmt.options(*runtime.match_eager_load_options())
            .order_by(*order_clause)
            .limit(limit)
        ).all()
    ]
    return _match_read_items(db, matches, runtime)
