from app.api.routes.admin_match_export_utils import _admin_attr


def _filter_match_export_rows(
    db,
    matches: list,
    *,
    notice: str | None,
    risk: str | None,
    geo_quality: str | None,
    time_status: str | None,
    action: str | None,
) -> list:
    match_notice_state = _admin_attr("_match_notice_state", lambda item, _db=None: None)
    match_risk_state = _admin_attr("_match_risk_state", lambda item: None)
    if notice:
        matches = [item for item in matches if match_notice_state(item, db) == notice]
    if risk:
        matches = [item for item in matches if match_risk_state(item) == risk]
    matches = _admin_attr("_filter_matches_by_geo_quality", lambda items, _value: items)(
        matches, geo_quality
    )
    matches = _admin_attr("_filter_matches_by_time_status", lambda items, _value: items)(
        matches, time_status
    )
    matches = _admin_attr("_filter_matches_by_action", lambda items, _value: items)(
        matches, action
    )
    return matches
