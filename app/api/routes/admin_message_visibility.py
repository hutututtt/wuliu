from app.models import Message


def _message_hidden_from_list(message: Message) -> bool:
    raw_payload = message.raw_payload or {}
    if raw_payload.get("_split_from_message_id"):
        return True
    if message.external_msg_id and "::segment::" in message.external_msg_id:
        return True
    return message.classification == "auto_reply_duplicate"
