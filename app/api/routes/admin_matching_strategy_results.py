from typing import Any

from app.api.routes.admin_matching_strategy_content import (
    _map_provider_plan,
    _matching_cost_controls,
    _matching_factors,
    _matching_implementation_status,
    _matching_mode_notes,
    _matching_rollout_steps,
    _matching_strategy_decision,
)
from app.api.routes.admin_models import MatchingStrategyRead


def _matching_strategy_read(
    *,
    route_cache_count: int,
    cached_points: int,
    amap_configured: bool,
    matching_service: Any,
) -> MatchingStrategyRead:
    provider_plan = _map_provider_plan()
    mode, provider, distance_mode, notes = _matching_mode_notes()
    return MatchingStrategyRead(
        mode=mode,
        provider=provider,
        distance_mode=distance_mode,
        decision=_matching_strategy_decision(),
        need_geo=True,
        selected_provider=str(provider_plan["selected_provider"]),
        selected_provider_reason=str(provider_plan["selected_provider_reason"]),
        free_quota_summary=str(provider_plan["free_quota_summary"]),
        min_recommend_score=matching_service.MIN_RECOMMEND_SCORE,
        pickup_near_km=matching_service.PICKUP_NEAR_KM,
        pickup_acceptable_km=matching_service.PICKUP_ACCEPTABLE_KM,
        destination_near_km=matching_service.DESTINATION_NEAR_KM,
        destination_acceptable_km=matching_service.DESTINATION_ACCEPTABLE_KM,
        route_pass_near_km=matching_service.ROUTE_PASS_NEAR_KM,
        route_pass_acceptable_km=matching_service.ROUTE_PASS_ACCEPTABLE_KM,
        detour_near_km=matching_service.DETOUR_NEAR_KM,
        detour_acceptable_km=matching_service.DETOUR_ACCEPTABLE_KM,
        detour_max_ratio=matching_service.DETOUR_MAX_RATIO,
        amap_configured=amap_configured,
        route_cache_count=route_cache_count,
        free_quota_note=str(provider_plan["free_quota_note"]),
        cost_controls=_matching_cost_controls(),
        matching_factors=_matching_factors(),
        rollout_steps=_matching_rollout_steps(),
        docs=provider_plan["docs"],
        notes=notes,
        implementation_status=_matching_implementation_status(
            cached_points,
            route_cache_count,
        ),
    )
