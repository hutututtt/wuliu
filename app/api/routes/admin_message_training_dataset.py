from fastapi import Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.routes.admin_message_training_dataset_exports import (
    _message_training_dataset_content,
    _message_training_dataset_response,
)
from app.api.routes.admin_message_training_filters import _training_samples_from_messages
from app.db.session import get_db


def export_message_training_dataset(db: Session = Depends(get_db)) -> Response:
    samples = _training_samples_from_messages(db)
    content = _message_training_dataset_content(samples)
    return _message_training_dataset_response(content)
