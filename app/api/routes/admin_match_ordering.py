import sys
from typing import Any

from sqlalchemy import case

from app.api.routes.admin_match_rankings import (
    _match_action_rank,
    _match_status_rank,
)
from app.models import MatchRecord


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _sort_matches_for_dispatch(
    matches: list[MatchRecord], sort: str = "recommended"
) -> list[MatchRecord]:
    if sort == "score":
        return sorted(
            matches,
            key=lambda item: (float(item.score or 0), item.updated_at, item.id),
            reverse=True,
        )
    if sort == "newest":
        return sorted(matches, key=lambda item: (item.updated_at, item.id), reverse=True)
    if sort == "oldest":
        return sorted(matches, key=lambda item: (item.updated_at, item.id))
    return sorted(
        matches,
        key=lambda item: (
            _admin_attr("_match_action_rank", _match_action_rank)(item),
            -_match_status_rank(item.status),
            float(item.score or 0),
            item.updated_at,
            item.id,
        ),
        reverse=True,
    )


def _match_order_clause(sort: str):
    if sort == "score":
        return (MatchRecord.score.desc(), MatchRecord.updated_at.desc(), MatchRecord.id.desc())
    if sort == "newest":
        return (MatchRecord.updated_at.desc(), MatchRecord.id.desc())
    if sort == "oldest":
        return (MatchRecord.updated_at.asc(), MatchRecord.id.asc())
    status_rank = case(
        (MatchRecord.status == "recommended", 0),
        (MatchRecord.status == "confirmed", 1),
        (MatchRecord.status == "completed", 2),
        (MatchRecord.status == "rejected", 3),
        (MatchRecord.status == "superseded", 4),
        else_=9,
    )
    return (
        status_rank.asc(),
        MatchRecord.score.desc(),
        MatchRecord.updated_at.desc(),
        MatchRecord.id.desc(),
    )
