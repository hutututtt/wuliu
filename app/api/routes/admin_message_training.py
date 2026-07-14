from fastapi import APIRouter

from app.api.routes import admin_message_training_runs
from app.api.routes.admin_message_training_auto_label import (
    auto_label_message_training_samples,
)
from app.api.routes.admin_message_training_filters import (
    _auto_review_filter,
    _is_auto_training_label,
    _message_training_text,
    _training_samples_from_messages,
    _unlabeled_training_messages,
)
from app.api.routes.admin_message_training_labels import update_message_training_label
from app.api.routes.admin_message_training_status import (
    _message_training_status,
    export_message_training_dataset,
    get_message_training_status,
)
from app.api.routes.admin_message_training_runs import (
    train_message_filter_from_labeled_messages,
    train_message_filter_from_simulated_messages,
)
from app.api.routes.admin_models import (
    MessageTrainingAutoLabelRead,
    MessageTrainingLabelUpdate,
    MessageTrainingStatusRead,
)
from app.schemas.message import MessageRead

router = APIRouter()
router.include_router(admin_message_training_runs.router)


router.add_api_route(
    "/messages/training/status",
    get_message_training_status,
    methods=["GET"],
    response_model=MessageTrainingStatusRead,
)
router.add_api_route(
    "/messages/training/export",
    export_message_training_dataset,
    methods=["GET"],
)
router.add_api_route(
    "/messages/training/auto-label",
    auto_label_message_training_samples,
    methods=["POST"],
    response_model=MessageTrainingAutoLabelRead,
)
router.add_api_route(
    "/messages/{message_id}/training-label",
    update_message_training_label,
    methods=["PATCH"],
    response_model=MessageRead,
)
