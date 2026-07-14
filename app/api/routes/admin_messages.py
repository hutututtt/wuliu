from fastapi import APIRouter

from app.api.routes import (
    admin_message_exports,
    admin_message_media,
    admin_message_reads,
    admin_message_reprocess,
)
from app.api.routes.admin_message_exports import export_messages
from app.api.routes.admin_message_latest_by_customer import _latest_messages_by_customer
from app.api.routes.admin_message_media import (
    get_message_media,
    transcribe_message_media,
    update_message_processed_content,
)
from app.api.routes.admin_message_queries import (
    _message_stmt,
    _pending_reply_customer_count,
    _pending_reply_customer_ids,
)
from app.api.routes.admin_message_reads import (
    list_attachment_messages,
    list_messages,
    list_recent_messages,
)
from app.api.routes.admin_message_reprocess import reprocess_message, reprocess_messages

router = APIRouter()
router.include_router(admin_message_exports.router)
router.include_router(admin_message_media.router)
router.include_router(admin_message_reads.router)
router.include_router(admin_message_reprocess.router)
