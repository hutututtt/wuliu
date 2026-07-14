from sqlalchemy import and_, func, or_

from app.api.routes.admin_message_training_sample_queries import (
    _training_samples_from_messages,
    _unlabeled_training_messages,
)
from app.api.routes.admin_message_training_text import (
    _is_auto_training_label,
    _message_training_text,
)
from app.models import Message
from app.services.local_message_filter import LABEL_BUSINESS, LABEL_OTHER


def _needs_ai_parse_review_filter():
    return func.json_extract(Message.parsing_meta, "$.parse_source") == "rule_ai_pending"


def _auto_review_filter():
    return or_(
        and_(
            Message.training_label.in_([LABEL_BUSINESS, LABEL_OTHER]),
            Message.training_note.like("auto:%"),
        ),
        _needs_ai_parse_review_filter(),
    )
