from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.routes.admin_message_training_filters import _auto_review_filter
from app.models import Message
from app.services.local_message_filter import LABEL_BUSINESS, LABEL_OTHER


def _manual_training_label_count(db: Session, label: str) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(Message)
            .where(
                Message.training_label == label,
                or_(Message.training_note.is_(None), ~Message.training_note.like("auto:%")),
            )
        )
        or 0
    )


def _manual_business_training_count(db: Session) -> int:
    return _manual_training_label_count(db, LABEL_BUSINESS)


def _manual_other_training_count(db: Session) -> int:
    return _manual_training_label_count(db, LABEL_OTHER)


def _auto_review_message_count(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(Message)
            .where(_auto_review_filter())
        )
        or 0
    )


def _unlabeled_customer_message_count(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(Message)
            .where(
                Message.sender_type == "customer",
                or_(Message.training_label.is_(None), Message.training_label == ""),
                or_(Message.content.is_not(None), Message.processed_content.is_not(None)),
            )
        )
        or 0
    )
