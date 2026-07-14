import sys
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_match_notice_queue_items import _match_notice_queue_item_for_match
from app.api.routes.admin_match_notice_read_helpers import (
    _notice_queue_sort_key,
    _notice_scan_bounds,
)
from app.api.routes.admin_models import MatchNoticeQueueItem
from app.db.session import get_db
from app.models import MatchRecord

router = APIRouter()


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _query_value(value, default=None):
    return default if value.__class__.__module__ == "fastapi.params" else value


@router.get("/match-notices", response_model=list[MatchNoticeQueueItem])
def list_match_notices(
    status_filter: str | None = Query(
        default=None, alias="status", pattern="^(unnotified|stale|drafted|sent|blocked|failed)$"
    ),
    target: str | None = Query(default=None, pattern="^(cargo|driver)$"),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[MatchNoticeQueueItem]:
    status_filter = _query_value(status_filter)
    target = _query_value(target)
    limit = int(_query_value(limit, 200) or 200)
    items: list[MatchNoticeQueueItem] = []
    batch_size, max_scan = _notice_scan_bounds(limit)
    scanned = 0
    last_id: int | None = None
    notice_prefilter = _admin_attr(
        "_match_notice_status_prefilter", lambda _status: None
    )(status_filter)
    match_eager_load_options = _admin_attr("_match_eager_load_options", lambda: tuple())
    while scanned < max_scan:
        stmt = (
            select(MatchRecord)
            .options(*match_eager_load_options())
            .where(MatchRecord.status == "recommended")
            .order_by(MatchRecord.id.desc())
            .limit(min(batch_size, max_scan - scanned))
        )
        if notice_prefilter is not None:
            stmt = stmt.where(notice_prefilter)
        if last_id is not None:
            stmt = stmt.where(MatchRecord.id < last_id)
        matches = db.scalars(stmt).all()
        if not matches:
            break
        scanned += len(matches)
        last_id = matches[-1].id
        for match in matches:
            item = _match_notice_queue_item_for_match(
                db,
                match,
                status_filter=status_filter,
                target=target,
            )
            items.extend(item)
    result = sorted(
        items,
        key=_notice_queue_sort_key,
        reverse=False,
    )[:limit]
    _admin_attr("_commit_if_precheck_changed", lambda _session: None)(db)
    return result
