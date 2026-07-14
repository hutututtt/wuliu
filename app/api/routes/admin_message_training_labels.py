import sys
from datetime import UTC, datetime
from typing import Any

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_message_training_filters import _message_training_text
from app.api.routes.admin_message_training_results import (
    _message_training_label_log_changes,
    _message_training_label_summary,
)
from app.api.routes.admin_models import MessageTrainingLabelUpdate
from app.api.routes.admin_readers import message_read as _message_read
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db
from app.models import Message
from app.schemas.message import MessageRead
from app.services.local_message_filter import LABEL_BUSINESS
from app.services.reprocess_service import ReprocessService


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def update_message_training_label(
    message_id: int,
    payload: MessageTrainingLabelUpdate,
    db: Session = Depends(get_db),
) -> MessageRead:
    message = db.get(Message, message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="Message not found")
    if message.sender_type != "customer":
        raise HTTPException(status_code=400, detail="Only customer messages can be labeled")
    if not _message_training_text(message):
        raise HTTPException(status_code=400, detail="Message has no text for training")

    old_label = message.training_label
    label = payload.label or None
    note = (payload.note or "").strip() or None
    message.training_label = label
    message.training_note = note if label else None
    message.training_labeled_at = datetime.now(UTC).replace(tzinfo=None) if label else None
    _log_operation(
        db,
        action="label_message_training",
        entity_type="message",
        entity_id=message.id,
        summary=_message_training_label_summary(message_id=message.id, label=label),
        changes=_message_training_label_log_changes(
            message_id=message.id,
            old_label=old_label,
            new_label=label,
            note=message.training_note,
        ),
    )
    db.commit()
    if label == LABEL_BUSINESS and payload.reprocess:
        _admin_attr("ReprocessService", ReprocessService)(db).reprocess_messages(
            message_ids=[message.id]
        )
    db.refresh(message)
    return _message_read(db, message)
