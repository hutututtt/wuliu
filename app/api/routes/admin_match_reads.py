import sys
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes import admin_match_notice_reads
from app.api.routes.admin_match_export_utils import _query_value
from app.api.routes.admin_match_read_params import _match_list_params
from app.api.routes.admin_match_read_selection import _match_list_read_items
from app.api.routes.admin_match_notice_reads import (
    _match_notice_queue_item_for_match,
    list_match_notices,
)
from app.db.session import get_db
from app.schemas.match import MatchRecordRead

router = APIRouter()
router.include_router(admin_match_notice_reads.router)


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


@router.get("/matches", response_model=list[MatchRecordRead])
def list_matches(
    status_filter: str | None = Query(default=None, alias="status"),
    notice: str | None = Query(default=None, pattern="^(unnotified|drafted|sent|partial_sent|blocked|failed)$"),
    risk: str | None = Query(default=None, pattern="^(risk|trusted|neutral)$"),
    geo_quality: str | None = Query(default=None, pattern="^(high|medium|low)$"),
    time_status: str | None = Query(
        default=None,
        pattern="^(match|flexible|early|too_early|late|conflict|cargo_missing|driver_missing|missing)$",
    ),
    action: str | None = Query(
        default=None,
        pattern=(
            "^(notify_now|send_notice|fill_geo|confirm_time|wait_reply|manual_review|notice_failed|notice_blocked|"
            "complete_info|complete_trip|candidate|done|closed)$"
        ),
    ),
    q: str | None = Query(default=None),
    min_score: float | None = Query(default=None, ge=0, le=100),
    sort: str = Query(default="recommended", pattern="^(recommended|score|newest|oldest)$"),
    limit: int = Query(default=300, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[MatchRecordRead]:
    params = _match_list_params(
        status_filter=status_filter,
        notice=notice,
        risk=risk,
        geo_quality=geo_quality,
        time_status=time_status,
        action=action,
        q=q,
        min_score=min_score,
        sort=sort,
        limit=limit,
    )
    return _match_list_read_items(db, params, _admin_attr)
