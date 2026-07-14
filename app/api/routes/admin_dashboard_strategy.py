from app.services.matching_service import MIN_RECOMMEND_SCORE


def _dashboard_matching_strategy_snapshot(
    current_settings,
    provider_plan: dict[str, object],
) -> dict[str, object]:
    return {
        "need_geo": True,
        "selected_provider": provider_plan["selected_provider"],
        "free_quota_summary": provider_plan["free_quota_summary"],
        "amap_configured": bool(current_settings.amap_web_key),
        "distance_mode": "真实驾车距离优先"
        if current_settings.amap_web_key
        else "直线距离折算道路公里",
        "min_recommend_score": MIN_RECOMMEND_SCORE,
    }
