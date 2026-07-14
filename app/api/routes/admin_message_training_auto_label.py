import json
import sys
from datetime import UTC, datetime
from typing import Any

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_message_training_filters import (
    _message_training_text,
    _unlabeled_training_messages,
)
from app.api.routes.admin_message_training_auto_label_stats import (
    _AutoLabelStats,
    _auto_label_log_changes,
    _auto_label_result,
    _auto_label_summary,
    _record_auto_label_change,
    _record_auto_label_skip,
)
from app.api.routes.admin_message_training_runtime import _message_filter_paths
from app.api.routes.admin_models import (
    MessageTrainingAutoLabelRead,
    MessageTrainingAutoLabelRequest,
)
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db
from app.services.local_message_filter import (
    LABEL_BUSINESS,
    LABEL_OTHER,
    load_or_train_hybrid_filter,
)


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def auto_label_message_training_samples(
    payload: MessageTrainingAutoLabelRequest,
    db: Session = Depends(get_db),
) -> MessageTrainingAutoLabelRead:
    model_path, fasttext_model_path, _, _ = _message_filter_paths()
    try:
        model = _admin_attr("load_or_train_hybrid_filter", load_or_train_hybrid_filter)(
            model_path,
            fasttext_model_path=fasttext_model_path,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500, detail=f"加载消息过滤模型失败：{exc}") from exc

    messages = _unlabeled_training_messages(db, payload.limit)
    now = datetime.now(UTC).replace(tzinfo=None)
    stats = _AutoLabelStats(
        scanned=len(messages),
        min_confidence=payload.min_confidence,
    )
    for message in messages:
        text_value = _message_training_text(message)
        if not text_value:
            _record_auto_label_skip(stats)
            continue
        prediction = model.predict(text_value)
        if prediction.confidence < payload.min_confidence:
            _record_auto_label_skip(stats)
            continue
        label = LABEL_BUSINESS if prediction.is_business else LABEL_OTHER
        message.training_label = label
        message.training_note = (
            f"auto:{prediction.strategy},confidence={prediction.confidence}"
        )
        message.training_labeled_at = now
        _record_auto_label_change(stats, message_id=message.id, label=label)

    if stats.changed_ids:
        _log_operation(
            db,
            action="auto_label_message_training",
            entity_type="message",
            entity_id=None,
            summary=_auto_label_summary(stats),
            changes=_auto_label_log_changes(stats),
        )
    db.commit()
    return _auto_label_result(stats)
