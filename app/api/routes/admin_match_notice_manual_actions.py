from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_notice_item_selection import _unique_notice_send_items
from app.api.routes.admin_match_notice_manual_items import (
    _manual_notice_batch_error_item,
    _manual_notice_batch_success_item,
)
from app.api.routes.admin_match_notice_manual_item_actions import _mark_match_notice_manual_sent
from app.api.routes.admin_match_notice_manual_results import (
    _manual_notice_batch_counts,
    _manual_notice_batch_log_changes,
    _manual_notice_batch_result,
    _manual_notice_batch_summary,
    _manual_notice_read,
)
from app.api.routes.admin_models import (
    MatchNoticeBatchManualMarkRequest,
    MatchNoticeBatchManualMarkResult,
    MatchNoticeBatchManualMarkResultItem,
    MatchNoticeManualMarkRequest,
    MatchNoticeRead,
)
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db

router = APIRouter()


@router.post("/match-notices/manual-sent", response_model=MatchNoticeBatchManualMarkResult)
def mark_match_notices_manual_sent(
    payload: MatchNoticeBatchManualMarkRequest,
    db: Session = Depends(get_db),
) -> MatchNoticeBatchManualMarkResult:
    results: list[MatchNoticeBatchManualMarkResultItem] = []
    closed_reply_failed_follow_ups = 0
    for item in _unique_notice_send_items(payload.items):
        try:
            _, customer_id, closed_count = _admin_attr(
                "_mark_match_notice_manual_sent", _mark_match_notice_manual_sent
            )(
                db,
                item.match_id,
                item.target,
                note=payload.note,
            )
            closed_reply_failed_follow_ups += closed_count
            results.append(_manual_notice_batch_success_item(item, customer_id))
        except HTTPException as exc:
            results.append(_manual_notice_batch_error_item(item, exc))
    marked, failed = _manual_notice_batch_counts(results)
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="manual_notice_batch_sent",
        entity_type="match",
        entity_id=None,
        summary=_manual_notice_batch_summary(marked=marked, failed=failed),
        changes=_manual_notice_batch_log_changes(
            results,
            marked=marked,
            failed=failed,
            note=payload.note,
            closed_reply_failed_follow_ups=closed_reply_failed_follow_ups,
        ),
    )
    db.commit()
    return _manual_notice_batch_result(results, marked=marked, failed=failed)


@router.post("/match-notices/{match_id}/{target}/manual-sent", response_model=MatchNoticeRead)
def mark_match_notice_manual_sent(
    match_id: int,
    target: str,
    payload: MatchNoticeManualMarkRequest,
    db: Session = Depends(get_db),
) -> MatchNoticeRead:
    content, customer_id, _ = _admin_attr(
        "_mark_match_notice_manual_sent", _mark_match_notice_manual_sent
    )(
        db,
        match_id,
        target,
        note=payload.note,
    )
    db.commit()
    return _manual_notice_read(target=target, customer_id=customer_id, content=content)
