from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_notice_item_selection import _unique_notice_send_items
from app.api.routes.admin_match_notice_send_item_actions import _send_match_notice_item
from app.api.routes.admin_match_notice_send_results import (
    _match_notice_send_counts,
    _match_notice_send_log_changes,
    _match_notice_send_result,
    _match_notice_send_summary,
)
from app.api.routes.admin_models import (
    MatchNoticeBatchSendRequest,
    MatchNoticeBatchSendResult,
    MatchNoticeBatchSendResultItem,
)
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db

router = APIRouter()


@router.post("/match-notices/send", response_model=MatchNoticeBatchSendResult)
async def send_match_notices(
    payload: MatchNoticeBatchSendRequest,
    db: Session = Depends(get_db),
) -> MatchNoticeBatchSendResult:
    results: list[MatchNoticeBatchSendResultItem] = []
    for item in _unique_notice_send_items(payload.items):
        results.append(await _send_match_notice_item(db, item, admin_attr=_admin_attr))
    sent, failed = _match_notice_send_counts(results)
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="send_notice",
        entity_type="match",
        entity_id=None,
        summary=_match_notice_send_summary(sent=sent, failed=failed),
        changes=_match_notice_send_log_changes(results, sent=sent, failed=failed),
    )
    db.commit()
    return _match_notice_send_result(results, sent=sent, failed=failed)
