from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_message_training_filters import _training_samples_from_messages
from app.api.routes.admin_message_training_run_execution import _run_message_filter_training
from app.api.routes.admin_message_training_results import (
    _ensure_training_samples_ready,
    _message_training_log_changes,
    _message_training_run_read,
    _message_training_summary,
    _training_label_counts,
)
from app.api.routes.admin_message_training_runtime import _message_filter_paths
from app.api.routes.admin_models import MessageTrainingRunRead, MessageTrainingRunRequest
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db

router = APIRouter()


@router.post("/messages/training/train", response_model=MessageTrainingRunRead)
def train_message_filter_from_labeled_messages(
    payload: MessageTrainingRunRequest,
    db: Session = Depends(get_db),
) -> MessageTrainingRunRead:
    samples = _training_samples_from_messages(db)
    model_path, fasttext_model_path, report_path, dataset_path = _message_filter_paths()
    business_total, other_total = _training_label_counts(samples)
    _ensure_training_samples_ready(
        samples,
        min_samples=payload.min_samples,
        business_total=business_total,
        other_total=other_total,
    )

    report, fasttext_report, hybrid_metrics = _run_message_filter_training(
        samples,
        model_path=model_path,
        fasttext_model_path=fasttext_model_path,
        report_path=report_path,
        dataset_path=dataset_path,
        threshold=payload.threshold,
        train_fasttext=payload.train_fasttext,
    )

    _log_operation(
        db,
        action="train_message_filter",
        entity_type="message",
        entity_id=None,
        summary=_message_training_summary(len(samples)),
        changes=_message_training_log_changes(
            samples=len(samples),
            business_total=business_total,
            other_total=other_total,
            train_fasttext=payload.train_fasttext,
            report=report,
            hybrid_metrics=hybrid_metrics,
        ),
    )
    db.commit()
    return _message_training_run_read(
        samples=len(samples),
        business_total=business_total,
        other_total=other_total,
        dataset_path=dataset_path,
        model_path=model_path,
        fasttext_model_path=fasttext_model_path,
        report_path=report_path,
        train_fasttext=payload.train_fasttext,
        report=report,
        fasttext_report=fasttext_report,
        hybrid_metrics=hybrid_metrics,
    )
