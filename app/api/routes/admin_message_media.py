from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.routes.admin_constants import ATTACHMENT_MESSAGE_TYPES
from app.api.routes.admin_message_media_helpers import (
    _admin_attr,
    _ensure_customer_message,
    _ensure_message_has_media,
    _fetch_wecom_media,
    _media_response,
    _message_or_404,
)
from app.api.routes.admin_message_processed_content_actions import (
    _update_message_processed_content,
)
from app.api.routes.admin_message_media_results import (
    _transcribe_message_media_log_changes,
    _transcribe_message_media_summary,
)
from app.api.routes.admin_message_transcription import _transcribe_attachment_message
from app.api.routes.admin_models import MessageProcessedContentUpdate
from app.api.routes.admin_readers import message_read as _message_read
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db
from app.models import Message
from app.schemas.message import MessageRead
from app.services.reprocess_service import ReprocessService

router = APIRouter()


@router.get("/messages/{message_id}/media")
async def get_message_media(message_id: int, db: Session = Depends(get_db)) -> Response:
    message = _message_or_404(db, message_id)
    _ensure_message_has_media(message)
    content, content_type, filename = await _fetch_wecom_media(
        str(message.media_id),
        http_error_detail="WeCom media request failed",
    )
    return _media_response(content, content_type, filename)


@router.patch("/messages/{message_id}/processed-content", response_model=MessageRead)
def update_message_processed_content(
    message_id: int,
    payload: MessageProcessedContentUpdate,
    db: Session = Depends(get_db),
) -> MessageRead:
    return _update_message_processed_content(message_id, payload, db)


@router.post("/messages/{message_id}/transcribe", response_model=MessageRead)
async def transcribe_message_media(message_id: int, db: Session = Depends(get_db)) -> MessageRead:
    message = _message_or_404(db, message_id)
    _ensure_customer_message(message, "Only customer messages can be transcribed")
    if message.msg_type not in ATTACHMENT_MESSAGE_TYPES:
        raise HTTPException(status_code=400, detail="Only attachment messages can be transcribed")

    result = await _transcribe_attachment_message(message)
    message.processed_content = result.text.strip()
    reprocess_result = _admin_attr("ReprocessService", ReprocessService)(db).reprocess_messages(
        limit=1,
        message_ids=[message.id],
    )
    _log_operation(
        db,
        action="transcribe_message_media",
        entity_type="message",
        entity_id=message.id,
        summary=_transcribe_message_media_summary(message.id),
        changes=_transcribe_message_media_log_changes(
            reprocess_result,
            message=message,
            transcription=result,
        ),
    )
    db.commit()
    db.refresh(message)
    return _message_read(db, message)
