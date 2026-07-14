from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_message_reprocess_helpers import (
    _reprocessable_message_or_error,
    _reprocess_batch_log_changes,
    _reprocess_batch_summary,
    _reprocess_candidate_message_ids,
    _reprocess_single_log_changes,
    _reprocess_single_summary,
)
from app.api.routes.admin_message_reprocess_selection import (
    _reprocess_candidate_stmt,
    _reprocess_filters_applied,
)
from app.api.routes.admin_models import ReprocessResult
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db
from app.services.reprocess_service import ReprocessService

router = APIRouter()


@router.post("/messages/reprocess", response_model=ReprocessResult)
def reprocess_messages(
    limit: int = Query(default=500, ge=1, le=5000),
    q: str | None = None,
    customer_id: int | None = None,
    classification: str | None = None,
    training_label: str | None = None,
    reply_only: bool = False,
    db: Session = Depends(get_db),
) -> dict[str, int]:
    stmt = _reprocess_candidate_stmt(
        q=q,
        customer_id=customer_id,
        classification=classification,
        training_label=training_label,
        reply_only=reply_only,
        db=db,
    )
    message_ids = _reprocess_candidate_message_ids(db, stmt, limit)
    result = _admin_attr("ReprocessService", ReprocessService)(db).reprocess_messages(
        limit=limit, message_ids=message_ids
    )
    _log_operation(
        db,
        action="reprocess",
        entity_type="message",
        entity_id=None,
        summary=_reprocess_batch_summary(result),
        changes=_reprocess_batch_log_changes(
            result,
            filtered=_reprocess_filters_applied(
                q=q,
                customer_id=customer_id,
                classification=classification,
                training_label=training_label,
                reply_only=reply_only,
            ),
            candidate_messages=len(message_ids),
        ),
    )
    db.commit()
    return result


@router.post("/messages/{message_id}/reprocess", response_model=ReprocessResult)
def reprocess_message(
    message_id: int,
    db: Session = Depends(get_db),
) -> dict[str, int]:
    message = _reprocessable_message_or_error(db, message_id)
    result = _admin_attr("ReprocessService", ReprocessService)(db).reprocess_messages(
        limit=1, message_ids=[message.id]
    )
    _log_operation(
        db,
        action="reprocess",
        entity_type="message",
        entity_id=message.id,
        summary=_reprocess_single_summary(message.id),
        changes=_reprocess_single_log_changes(result, message_id=message.id),
    )
    db.commit()
    return result
