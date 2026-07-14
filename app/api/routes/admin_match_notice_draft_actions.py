from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_notice_item_selection import (
    _auto_draft_notice_items,
    _unique_notice_send_items,
)
from app.api.routes.admin_match_notice_draft_item_actions import _draft_match_notice_item
from app.api.routes.admin_match_notice_draft_results import (
    _match_notice_auto_draft_log_changes,
    _match_notice_auto_draft_summary,
    _match_notice_draft_counts,
    _match_notice_draft_log_changes,
    _match_notice_empty_draft_result,
    _match_notice_draft_result,
    _match_notice_draft_summary,
)
from app.api.routes.admin_models import (
    MatchNoticeAutoDraftRequest,
    MatchNoticeBatchDraftResult,
    MatchNoticeBatchDraftResultItem,
    MatchNoticeDraftRequest,
)
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db

router = APIRouter()


@router.post("/match-notices/draft", response_model=MatchNoticeBatchDraftResult)
def draft_match_notices(
    payload: MatchNoticeDraftRequest,
    db: Session = Depends(get_db),
) -> MatchNoticeBatchDraftResult:
    results: list[MatchNoticeBatchDraftResultItem] = []
    for item in _unique_notice_send_items(payload.items):
        results.append(_draft_match_notice_item(db, item, admin_attr=_admin_attr))
    drafted, failed = _match_notice_draft_counts(results)
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="draft_notice",
        entity_type="match",
        entity_id=None,
        summary=_match_notice_draft_summary(drafted=drafted, failed=failed),
        changes=_match_notice_draft_log_changes(
            results,
            drafted=drafted,
            failed=failed,
        ),
    )
    db.commit()
    return _match_notice_draft_result(results, drafted=drafted, failed=failed)


@router.post("/match-notices/auto-draft", response_model=MatchNoticeBatchDraftResult)
def auto_draft_match_notices(
    payload: MatchNoticeAutoDraftRequest,
    db: Session = Depends(get_db),
) -> MatchNoticeBatchDraftResult:
    items = _auto_draft_notice_items(db, payload, _admin_attr)
    if not items:
        return _match_notice_empty_draft_result()
    result = _admin_attr("draft_match_notices", draft_match_notices)(
        MatchNoticeDraftRequest(items=items[: payload.limit * 2]), db
    )
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="auto_draft_notice",
        entity_type="match",
        entity_id=None,
        summary=_match_notice_auto_draft_summary(
            drafted=result.drafted,
            failed=result.failed,
        ),
        changes=_match_notice_auto_draft_log_changes(
            target=payload.target,
            limit=payload.limit,
            candidate_count=len(items),
            drafted=result.drafted,
            failed=result.failed,
        ),
    )
    db.commit()
    return result
