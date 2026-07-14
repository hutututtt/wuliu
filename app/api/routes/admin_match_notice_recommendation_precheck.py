from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_constants import ACTIVE_MATCH_STATUSES
from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_notice_precheck_helpers import (
    _recommendation_hard_block_reason,
)
from app.models import Cargo, MatchRecord, Vehicle
from app.services.matching_service import (
    MIN_RECOMMEND_SCORE,
    MatchingService,
    mark_match_superseded,
)


def _match_current_recommendation_readiness(
    db: Session,
    match: MatchRecord,
    cargo: Cargo,
    vehicle: Vehicle,
) -> tuple[bool, str | None]:
    if match.status != "recommended":
        return True, None
    matcher = MatchingService(db)
    score, reason, details = matcher._score(cargo, vehicle)
    if matcher._should_skip_recommendation(details):
        reason_text = _recommendation_hard_block_reason(details)
        mark_match_superseded(match, f"通知前复核：推荐拦截：{reason_text}")
        match.details = matcher._merge_match_details(match.details, details)
        _admin_attr("_reopen_cargo_if_without_active_match", lambda *_args: None)(
            db, cargo
        )
        db.info["match_precheck_changed"] = True
        return False, f"当前匹配已失效：{reason_text}"
    if score < MIN_RECOMMEND_SCORE:
        mark_match_superseded(
            match,
            f"通知前复核：推荐失效：分数{score}低于阈值{MIN_RECOMMEND_SCORE}",
        )
        match.details = matcher._merge_match_details(match.details, details)
        _admin_attr("_reopen_cargo_if_without_active_match", lambda *_args: None)(
            db, cargo
        )
        db.info["match_precheck_changed"] = True
        return False, f"当前匹配已失效：分数{score}低于阈值{MIN_RECOMMEND_SCORE}"
    match.score = score
    match.reason = reason
    match.details = matcher._merge_match_details(match.details, details)
    return True, None


def _reopen_cargo_if_without_active_match(db: Session, cargo: Cargo) -> None:
    if cargo.status != "matched":
        return
    db.flush()
    has_active_match = db.scalar(
        select(MatchRecord.id)
        .where(
            MatchRecord.cargo_id == cargo.id,
            MatchRecord.status.in_(ACTIVE_MATCH_STATUSES),
        )
        .limit(1)
    )
    if not has_active_match:
        cargo.status = "pending_match"
        db.flush()


def _commit_if_precheck_changed(db: Session) -> None:
    if db.info.pop("match_precheck_changed", False):
        db.commit()
