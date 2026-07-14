from typing import Any

from app.models import Message


def _processed_content_reprocess_log_changes(
    result: dict[str, int],
    *,
    message: Message,
) -> dict[str, object]:
    return {
        **result,
        "message_id": message.id,
        "msg_type": message.msg_type,
        "has_processed_content": True,
    }


def _processed_content_reprocess_summary(message_id: int) -> str:
    return f"更新消息识别文本并重算：#{message_id}"


def _processed_content_update_log_changes(
    *,
    message: Message,
) -> dict[str, object]:
    return {
        "message_id": message.id,
        "msg_type": message.msg_type,
        "has_processed_content": bool(message.processed_content),
        "reprocess": False,
    }


def _processed_content_update_summary(message_id: int) -> str:
    return f"更新消息识别文本：#{message_id}"


def _transcribe_message_media_log_changes(
    result: dict[str, int],
    *,
    message: Message,
    transcription: Any,
) -> dict[str, object]:
    return {
        **result,
        "message_id": message.id,
        "msg_type": message.msg_type,
        "source": transcription.source,
        "confidence": transcription.confidence,
    }


def _transcribe_message_media_summary(message_id: int) -> str:
    return f"自动识别附件消息：#{message_id}"
