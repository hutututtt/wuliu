from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_notice_readiness_reasons import (
    _match_business_notice_basic_block_reason,
    _match_business_notice_completeness_block_reason,
)
from app.api.routes.admin_match_notice_recommendation_precheck import (
    _match_current_recommendation_readiness,
)
from app.models import Cargo, Driver, MatchRecord, Vehicle


def _match_business_notice_readiness(
    match: MatchRecord,
    cargo: Cargo | None,
    vehicle: Vehicle | None,
    driver: Driver | None,
    *,
    db: Session | None = None,
    recheck_current_match: bool = False,
) -> tuple[bool, str | None]:
    block_reason = _match_business_notice_basic_block_reason(
        match,
        cargo,
        vehicle,
        driver,
    )
    if block_reason:
        return False, block_reason
    completeness = _admin_attr(
        "_current_match_business_completeness", lambda _cargo, _vehicle: {}
    )(cargo, vehicle)
    block_reason = _match_business_notice_completeness_block_reason(completeness)
    if block_reason:
        return False, block_reason
    if recheck_current_match and db is not None:
        current_ready, current_reason = _admin_attr(
            "_match_current_recommendation_readiness",
            _match_current_recommendation_readiness,
        )(
            db,
            match,
            cargo,
            vehicle,
        )
        if not current_ready:
            return False, current_reason
    return True, None
