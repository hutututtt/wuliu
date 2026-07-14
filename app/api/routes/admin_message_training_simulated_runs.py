from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_message_training_run_execution import _run_message_filter_training
from app.api.routes.admin_message_training_results import (
    _message_training_run_read,
    _simulated_message_training_log_changes,
    _simulated_message_training_summary,
    _training_label_counts,
)
from app.api.routes.admin_message_training_runtime import (
    _admin_attr,
    _message_filter_paths,
)
from app.api.routes.admin_models import MessageTrainingRunRead, MessageTrainingSimulatedRunRequest
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db
from app.services.local_message_filter import DEFAULT_REPORT_PATH, generate_simulated_samples

router = APIRouter()


@router.post("/messages/training/train-simulated", response_model=MessageTrainingRunRead)
def train_message_filter_from_simulated_messages(
    payload: MessageTrainingSimulatedRunRequest,
    db: Session = Depends(get_db),
) -> MessageTrainingRunRead:
    samples = _admin_attr("generate_simulated_samples", generate_simulated_samples)(
        total=payload.total,
        valid_ratio=payload.valid_ratio,
        seed=payload.seed,
    )
    model_path, fasttext_model_path, report_path, _ = _message_filter_paths()
    dataset_path = Path(_admin_attr("DEFAULT_REPORT_PATH", DEFAULT_REPORT_PATH)).with_name(
        "simulated_message_filter_train.jsonl"
    )
    business_total, other_total = _training_label_counts(samples)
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
        action="train_simulated_message_filter",
        entity_type="message",
        entity_id=None,
        summary=_simulated_message_training_summary(len(samples)),
        changes=_simulated_message_training_log_changes(
            samples=len(samples),
            business_total=business_total,
            other_total=other_total,
            valid_ratio=payload.valid_ratio,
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
