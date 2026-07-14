from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_dashboard_analytics_helpers import _percent, _route_key
from app.api.routes.admin_dashboard_analytics_values import (
    _dashboard_ratio_label,
    _dashboard_response_label,
)
from app.api.routes.admin_dashboard_customer_metrics import (
    _customer_type_counts,
    _repeat_customer_metrics,
)
from app.api.routes.admin_dashboard_match_status_counts import (
    _match_status_counts_for_dashboard,
)
from app.api.routes.admin_dashboard_notice_metrics import (
    DASHBOARD_MATCH_SAMPLE_LIMIT,
    _match_notice_effective_status_facade,
    _match_notice_target_readiness_facade,
    _notice_funnel_metrics,
    _recent_match_sample,
)
from app.api.routes.admin_dashboard_route_metrics import _hot_route_counts
from app.models import MatchRecord


def _dashboard_analytics(
    db: Session,
    recent_notice_matches: list[MatchRecord] | None = None,
) -> dict[str, Any]:
    match_status_counts = _match_status_counts_for_dashboard(db)
    total_matches = sum(match_status_counts.values())
    confirmed_matches = match_status_counts.get("confirmed", 0)
    completed_matches = match_status_counts.get("completed", 0)
    settled_matches = confirmed_matches + completed_matches
    notice_metrics = _notice_funnel_metrics(db, recent_notice_matches)
    notice_total = notice_metrics["notice_total"]
    notice_sent = notice_metrics["notice_sent"]
    notice_replied = notice_metrics["notice_replied"]
    repeat_customers, customer_total = _repeat_customer_metrics(db)

    return {
        "match_conversion_rate": _percent(settled_matches, total_matches),
        "match_conversion_label": _dashboard_ratio_label(settled_matches, total_matches),
        "repeat_customers": repeat_customers,
        "repeat_customer_rate": _percent(repeat_customers, customer_total),
        "driver_response_rate": _percent(notice_replied, notice_sent),
        "driver_response_label": _dashboard_response_label(notice_replied, notice_sent),
        "notice_send_rate": _percent(notice_sent, notice_total),
        "notice_send_label": _dashboard_ratio_label(notice_sent, notice_total),
        "hot_routes": _hot_route_counts(db),
        "customer_type_counts": _customer_type_counts(db),
    }
