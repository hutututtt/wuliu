from app.models import Message


def _message_training_text(message: Message) -> str:
    return str(message.processed_content or message.content or "").strip()


def _is_auto_training_label(message: Message) -> bool:
    return str(message.training_note or "").strip().startswith("auto:")
