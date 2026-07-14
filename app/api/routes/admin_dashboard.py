from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_dashboard_analytics import _dashboard_analytics, _percent, _route_key
from app.api.routes.admin_dashboard_facades import (
    _follow_up_read_facade,
    _load_latest_kf_sync,
    _map_provider_plan_facade,
    _notice_queue_summary_facade,
    _pending_reply_customer_count_facade,
    _settings,
    _sync_notice_block_follow_ups_facade,
)
from app.api.routes.admin_dashboard_response_parts import (
    _dashboard_business,
    _dashboard_follow_ups,
    _dashboard_last_24h,
    _dashboard_matching_strategy_snapshot,
    _dashboard_recent_activity,
    _dashboard_response,
    _dashboard_since,
    _dashboard_status,
    _dashboard_totals,
)
from app.api.routes.admin_dashboard_notice_match_selection import (
    _dashboard_notice_queue_matches,
)
from app.api.routes.admin_dashboard_summaries import (
    _match_action_summary,
    _match_geo_quality_summary,
    _recent_match_sample,
    _session_missing_field_summary,
)
from app.api.routes.admin_stats import (
    count_by_status as _count_by_status,
    count_follow_ups_by_type as _count_follow_ups_by_type,
)
from app.db.session import get_db

router = APIRouter()


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db)) -> dict:
    current_settings = _settings()
    since = _dashboard_since()
    latest_sync = _load_latest_kf_sync()
    recent_activity = _dashboard_recent_activity(db, latest_sync)
    pending_replies = _pending_reply_customer_count_facade(db)
    _sync_notice_block_follow_ups_facade(db)
    recent_dashboard_matches = _recent_match_sample(
        db,
        ["recommended", "confirmed", "completed"],
    )
    notice_queue_matches = _dashboard_notice_queue_matches(recent_dashboard_matches)
    notice_queue = _notice_queue_summary_facade(db, notice_queue_matches)
    match_geo_quality = _match_geo_quality_summary(db, recent_dashboard_matches)
    match_action_summary = _match_action_summary(db, recent_dashboard_matches)
    session_missing_fields = _session_missing_field_summary(db)
    provider_plan = _map_provider_plan_facade()
    analytics = _dashboard_analytics(db, recent_dashboard_matches)
    return _dashboard_response(
        totals=_dashboard_totals(db, pending_replies),
        last_24h=_dashboard_last_24h(db, since),
        status=_dashboard_status(db, _count_by_status, _count_follow_ups_by_type),
        business=_dashboard_business(db),
        notice_queue=notice_queue,
        analytics=analytics,
        match_geo_quality=match_geo_quality,
        match_action_summary=match_action_summary,
        session_missing_fields=session_missing_fields,
        matching_strategy_snapshot=_dashboard_matching_strategy_snapshot(
            current_settings,
            provider_plan,
        ),
        follow_ups=_dashboard_follow_ups(db, _follow_up_read_facade),
        recent=recent_activity,
    )
