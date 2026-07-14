import sys
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_match_eager_loads import _match_eager_load_options
from app.models import MatchRecord

DASHBOARD_MATCH_SAMPLE_LIMIT = 2000


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _recent_match_sample(
    db: Session,
    statuses: list[str] | tuple[str, ...],
    *,
    limit: int = DASHBOARD_MATCH_SAMPLE_LIMIT,
    sort_by: str = "id",
) -> list[MatchRecord]:
    order_clause = (
        (MatchRecord.updated_at.desc(), MatchRecord.id.desc())
        if sort_by == "updated_at"
        else (MatchRecord.id.desc(),)
    )
    eager_options = _admin_attr("_match_eager_load_options", _match_eager_load_options)
    return list(
        db.scalars(
            select(MatchRecord)
            .options(*eager_options())
            .where(MatchRecord.status.in_(list(statuses)))
            .order_by(*order_clause)
            .limit(limit)
        ).all()
    )
