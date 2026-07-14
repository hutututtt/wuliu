from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.routes.admin_message_training_text import _message_training_text
from app.models import Message
from app.services.local_message_filter import LABEL_BUSINESS, LABEL_OTHER


def _training_samples_from_messages(db: Session) -> list[tuple[str, str]]:
    rows = db.scalars(
        select(Message)
        .where(
            Message.sender_type == "customer",
            Message.training_label.in_([LABEL_BUSINESS, LABEL_OTHER]),
            or_(Message.training_note.is_(None), ~Message.training_note.like("auto:%")),
            or_(Message.content.is_not(None), Message.processed_content.is_not(None)),
        )
        .order_by(Message.id.asc())
    ).all()
    samples: list[tuple[str, str]] = []
    for message in rows:
        text_value = _message_training_text(message)
        label = str(message.training_label or "")
        if text_value and label in {LABEL_BUSINESS, LABEL_OTHER}:
            samples.append((text_value, label))
    return samples


def _unlabeled_training_messages(db: Session, limit: int) -> list[Message]:
    return list(
        db.scalars(
            select(Message)
            .where(
                Message.sender_type == "customer",
                or_(Message.training_label.is_(None), Message.training_label == ""),
                or_(Message.content.is_not(None), Message.processed_content.is_not(None)),
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
        ).all()
    )
