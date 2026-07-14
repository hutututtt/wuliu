from app.api.routes.admin_match_action_advice import (
    _match_action_advice,
    _match_action_payload,
    _match_auto_notice_ready,
    _match_notice_target_statuses,
)
from app.api.routes.admin_match_filters import (
    _filter_matches_by_action,
    _filter_matches_by_geo_quality,
    _filter_matches_by_time_status,
    _match_action_rank,
    _match_order_clause,
    _match_status_rank,
    _sort_matches_for_dispatch,
)
from app.api.routes.admin_match_formatters import (
    _format_km,
    _format_money,
    _missing_geo_locations,
    _time_advice_text,
    _time_verdict_label,
)
from app.api.routes.admin_match_summary_parts import (
    _match_geo_quality,
    _match_summary_labels,
    _match_summary_sources,
)
from app.api.routes.admin_match_completeness import (
    _current_match_business_completeness,
    _match_business_completeness,
)
from app.api.routes.admin_match_dispatch_advice import _match_dispatch_advice
from app.api.routes.admin_match_summary_presenter import _match_summary
