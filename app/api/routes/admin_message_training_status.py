from datetime import datetime

from fastapi import Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_message_training_dataset import (
    export_message_training_dataset,
)
from app.api.routes.admin_message_training_runtime import (
    _load_training_report,
    _message_filter_paths,
)
from app.api.routes.admin_message_training_results import _message_training_status_read
from app.api.routes.admin_message_training_status_counts import (
    _auto_review_message_count,
    _manual_business_training_count,
    _manual_other_training_count,
    _unlabeled_customer_message_count,
)
from app.api.routes.admin_models import MessageTrainingStatusRead
from app.db.session import get_db


def _message_training_status(db: Session) -> MessageTrainingStatusRead:
    business_total = _manual_business_training_count(db)
    other_total = _manual_other_training_count(db)
    auto_review_total = _auto_review_message_count(db)
    unlabeled_customer_messages = _unlabeled_customer_message_count(db)
    model_path, fasttext_model_path, report_path, dataset_path = _message_filter_paths()
    report = _load_training_report(report_path)
    updated_at = None
    if report_path.exists():
        updated_at = datetime.fromtimestamp(report_path.stat().st_mtime)
    labeled_total = int(business_total) + int(other_total)
    return _message_training_status_read(
        labeled_total=labeled_total,
        business_total=int(business_total),
        other_total=int(other_total),
        auto_review_total=int(auto_review_total),
        unlabeled_customer_messages=int(unlabeled_customer_messages),
        model_path=model_path,
        fasttext_model_path=fasttext_model_path,
        report_path=report_path,
        dataset_path=dataset_path,
        updated_at=updated_at,
        report=report,
    )


def get_message_training_status(db: Session = Depends(get_db)) -> MessageTrainingStatusRead:
    return _message_training_status(db)
