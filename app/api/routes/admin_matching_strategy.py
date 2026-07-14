from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_matching_strategy_cache_counts import _matching_strategy_cache_counts
from app.api.routes.admin_models import MatchingStrategyRead
from app.api.routes.admin_matching_strategy_content import (
    _map_provider_plan,
    _matching_implementation_status,
    _matching_mode_notes,
)
from app.api.routes.admin_matching_strategy_results import _matching_strategy_read
from app.core.config import settings
from app.db.session import get_db

router = APIRouter()


@router.get("/matching/strategy", response_model=MatchingStrategyRead)
def get_matching_strategy(db: Session = Depends(get_db)) -> MatchingStrategyRead:
    from app.services import matching_service

    route_cache_count, cached_points = _matching_strategy_cache_counts(db)
    return _matching_strategy_read(
        route_cache_count=route_cache_count,
        cached_points=cached_points,
        amap_configured=bool(settings.amap_web_key),
        matching_service=matching_service,
    )
