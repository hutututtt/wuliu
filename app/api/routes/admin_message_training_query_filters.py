import sys
from typing import Any

from sqlalchemy import or_

from app.api.routes.admin_message_training_filters import _auto_review_filter
from app.models import Message
from app.services.local_message_filter import LABEL_BUSINESS, LABEL_OTHER


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _apply_message_training_label_filter(stmt, training_label: str | None):
    if not training_label:
        return stmt
    stmt = stmt.where(
        Message.sender_type == "customer",
        or_(Message.content.is_not(None), Message.processed_content.is_not(None)),
    )
    if training_label == "unlabeled":
        return stmt.where(or_(Message.training_label.is_(None), Message.training_label == ""))
    if training_label == "auto_review":
        auto_review_filter = _admin_attr("_auto_review_filter", _auto_review_filter)
        return stmt.where(auto_review_filter())
    if training_label == "labeled":
        return stmt.where(
            Message.training_label.in_([LABEL_BUSINESS, LABEL_OTHER]),
            or_(Message.training_note.is_(None), ~Message.training_note.like("auto:%")),
        )
    if training_label in {LABEL_BUSINESS, LABEL_OTHER}:
        return stmt.where(
            Message.training_label == training_label,
            or_(Message.training_note.is_(None), ~Message.training_note.like("auto:%")),
        )
    return stmt
