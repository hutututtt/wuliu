from typing import Any

from fastapi import HTTPException

from app.api.routes.admin_message_media_helpers import _admin_attr, _fetch_wecom_media
from app.models import Message
from app.services.attachment_transcription import AttachmentTranscriptionService


async def _transcribe_attachment_message(message: Message) -> Any:
    transcriber = _admin_attr("AttachmentTranscriptionService", AttachmentTranscriptionService)()
    result = transcriber.transcribe(msg_type=message.msg_type, payload=message.raw_payload or {})
    if result is None and message.media_id:
        content, content_type, _ = await _fetch_wecom_media(
            str(message.media_id),
            http_error_detail="Media transcription request failed",
        )
        result = await transcriber.transcribe_media(
            msg_type=message.msg_type,
            content=content,
            content_type=content_type,
        )

    if result is None or not result.text:
        raise HTTPException(status_code=422, detail="No text recognized from media")
    return result
