from pathlib import Path
from typing import Any

from app.api.routes.admin_models import MessageTrainingRunRead, MessageTrainingStatusRead


def _message_training_run_read(
    *,
    samples: int,
    business_total: int,
    other_total: int,
    dataset_path: Path,
    model_path: Path,
    fasttext_model_path: Path,
    report_path: Path,
    train_fasttext: bool,
    report: dict[str, Any],
    fasttext_report: dict[str, Any] | None,
    hybrid_metrics: dict[str, Any] | None,
) -> MessageTrainingRunRead:
    return MessageTrainingRunRead(
        trained=True,
        samples=samples,
        business_total=business_total,
        other_total=other_total,
        dataset_path=str(dataset_path),
        model_path=str(model_path),
        fasttext_model_path=str(fasttext_model_path) if train_fasttext else None,
        report_path=str(report_path),
        metrics=report.get("metrics") or {},
        hybrid_metrics=hybrid_metrics,
        fasttext=fasttext_report,
    )


def _message_training_status_read(
    *,
    labeled_total: int,
    business_total: int,
    other_total: int,
    auto_review_total: int,
    unlabeled_customer_messages: int,
    model_path: Path,
    fasttext_model_path: Path,
    report_path: Path,
    dataset_path: Path,
    updated_at: Any,
    report: dict[str, Any],
) -> MessageTrainingStatusRead:
    return MessageTrainingStatusRead(
        labeled_total=labeled_total,
        business_total=business_total,
        other_total=other_total,
        auto_review_total=auto_review_total,
        unlabeled_customer_messages=unlabeled_customer_messages,
        min_recommended_samples=200,
        ready_for_training=labeled_total >= 20 and business_total > 0 and other_total > 0,
        model_path=str(model_path),
        fasttext_model_path=str(fasttext_model_path),
        report_path=str(report_path),
        dataset_path=str(dataset_path),
        model_exists=model_path.exists(),
        fasttext_model_exists=fasttext_model_path.exists(),
        report_exists=report_path.exists(),
        updated_at=updated_at,
        report_metrics=report.get("metrics") if isinstance(report, dict) else None,
        hybrid_metrics=report.get("hybrid_metrics") if isinstance(report, dict) else None,
    )
