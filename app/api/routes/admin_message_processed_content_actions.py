from sqlalchemy.orm import Session

from app.api.routes.admin_message_media_helpers import (
    _admin_attr,
    _ensure_customer_message,
    _message_or_404,
)
from app.api.routes.admin_message_media_results import (
    _processed_content_reprocess_log_changes,
    _processed_content_reprocess_summary,
    _processed_content_update_log_changes,
    _processed_content_update_summary,
)
from app.api.routes.admin_message_processed_content import (
    _normalized_processed_content,
    _processed_content_should_reprocess,
)
from app.api.routes.admin_models import MessageProcessedContentUpdate
from app.api.routes.admin_readers import message_read as _message_read
from app.api.routes.admin_utils import log_operation as _log_operation
from app.schemas.message import MessageRead
from app.services.reprocess_service import ReprocessService


def _update_message_processed_content(
    message_id: int,
    payload: MessageProcessedContentUpdate,
    db: Session,
) -> MessageRead:
    message = _message_or_404(db, message_id)
    _ensure_customer_message(message, "Only customer messages can be reprocessed")

    message.processed_content = _normalized_processed_content(payload.processed_content)
    if _processed_content_should_reprocess(
        reprocess=payload.reprocess,
        processed_content=message.processed_content,
    ):
        result = _admin_attr("ReprocessService", ReprocessService)(db).reprocess_messages(
            limit=1,
            message_ids=[message.id],
        )
        summary = _processed_content_reprocess_summary(message.id)
        changes = _processed_content_reprocess_log_changes(result, message=message)
    else:
        db.commit()
        summary = _processed_content_update_summary(message.id)
        changes = _processed_content_update_log_changes(message=message)
    _log_operation(
        db,
        action="update_processed_content",
        entity_type="message",
        entity_id=message.id,
        summary=summary,
        changes=changes,
    )
    db.commit()
    db.refresh(message)
    return _message_read(db, message)
