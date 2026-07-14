from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.routes import admin_match_notice_exports
from app.api.routes.admin_match_export_params import _match_export_params
from app.api.routes.admin_match_export_queries import _match_export_row_items
from app.api.routes.admin_match_export_rows import MATCH_EXPORT_HEADERS, _match_export_row
from app.api.routes.admin_match_export_utils import _admin_attr
from app.api.routes.admin_match_notice_exports import export_match_notices
from app.api.routes.admin_utils import csv_response as _csv_response
from app.db.session import get_db

router = APIRouter()
router.include_router(admin_match_notice_exports.router)


@router.get("/export/matches")
def export_matches(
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
    db: Session = Depends(get_db),
) -> Response:
    params = _match_export_params(
        status_filter=status_filter,
        notice=notice,
        risk=risk,
        geo_quality=geo_quality,
        time_status=time_status,
        action=action,
        q=q,
        min_score=min_score,
        sort=sort,
    )
    row_items = _match_export_row_items(
        db,
        status_filter=params.status_filter,
        notice=params.notice,
        risk=params.risk,
        geo_quality=params.geo_quality,
        time_status=params.time_status,
        action=params.action,
        q=params.q,
        min_score=params.min_score,
        sort=params.sort,
    )
    _admin_attr("_sync_notice_block_follow_ups", lambda _session, _items=None: None)(db, [])
    return _csv_response(
        "matches.csv",
        MATCH_EXPORT_HEADERS,
        [_match_export_row(match, item, db) for match, item in row_items],
    )
