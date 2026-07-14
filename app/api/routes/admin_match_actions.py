import sys
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes import admin_match_notice_actions
from app.api.routes.admin_match_notice_actions import (
    _mark_match_notice_manual_sent,
    auto_draft_match_notices,
    create_match_notice_bundle,
    draft_match_notices,
    get_match_notice,
    mark_match_notice_manual_sent,
    mark_match_notices_manual_sent,
    send_match_notices,
)
from app.api.routes.admin_models import MatchRunResult
from app.api.routes.admin_match_run_results import _match_run_summary
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db
from app.services.matching_service import MatchingService

router = APIRouter()
router.include_router(admin_match_notice_actions.router)


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


@router.post("/matches/run", response_model=MatchRunResult)
def run_matches(db: Session = Depends(get_db)) -> dict[str, int]:
    result = _admin_attr("MatchingService", MatchingService)(db).match_all()
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="run",
        entity_type="match",
        entity_id=None,
        summary=_match_run_summary(result),
        changes=result,
    )
    db.commit()
    return result
