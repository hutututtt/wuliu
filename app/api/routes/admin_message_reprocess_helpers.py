from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Message


def _reprocessable_message_or_error(db: Session, message_id: int) -> Message:
    message = db.get(Message, message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="Message not found")
    if message.sender_type != "customer":
        raise HTTPException(status_code=400, detail="Only customer messages can be reprocessed")
    if not (message.content or message.processed_content):
        raise HTTPException(status_code=400, detail="Message has no text to reprocess")
    return message


def _reprocess_candidate_message_ids(db: Session, stmt, limit: int) -> list[int]:
    return [
        item.id
        for item in db.scalars(
            stmt.order_by(Message.created_at.asc()).limit(limit)
        ).all()
    ]


def _reprocess_batch_log_changes(
    result: dict[str, int],
    *,
    filtered: bool,
    candidate_messages: int,
) -> dict[str, int | bool]:
    return {
        **result,
        "filtered": filtered,
        "candidate_messages": candidate_messages,
    }


def _reprocess_batch_summary(result: dict[str, int]) -> str:
    return f"重算消息：处理 {result.get('processed', 0)} 条"


def _reprocess_single_log_changes(
    result: dict[str, int],
    *,
    message_id: int,
) -> dict[str, int]:
    return {
        **result,
        "message_id": message_id,
    }


def _reprocess_single_summary(message_id: int) -> str:
    return f"重算单条消息：#{message_id}"
