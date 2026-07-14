from fastapi import APIRouter

from app.api.routes import admin_avatar_proxy, admin_message_parser_debug
from app.api.routes.admin_avatar_proxy import proxy_avatar
from app.api.routes.admin_message_parser_debug import debug_message_parser

router = APIRouter()
router.include_router(admin_avatar_proxy.router)
router.include_router(admin_message_parser_debug.router)
