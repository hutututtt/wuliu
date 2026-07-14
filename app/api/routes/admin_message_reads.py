from fastapi import APIRouter

from app.api.routes.admin_message_attachment_reads import list_attachment_messages
from app.api.routes.admin_message_list_reads import list_messages
from app.api.routes.admin_message_recent_reads import list_recent_messages
from app.schemas.message import MessageListRead, MessageRead

router = APIRouter()

router.add_api_route(
    "/messages/recent",
    list_recent_messages,
    methods=["GET"],
    response_model=list[MessageRead],
)
router.add_api_route(
    "/messages",
    list_messages,
    methods=["GET"],
    response_model=MessageListRead,
)
router.add_api_route(
    "/messages/attachments",
    list_attachment_messages,
    methods=["GET"],
    response_model=MessageListRead,
)

__all__ = [
    "list_attachment_messages",
    "list_messages",
    "list_recent_messages",
    "router",
]
