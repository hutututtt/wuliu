import sys
from typing import Any

import httpx
from fastapi import HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.models import Message
from app.services.wecom_client import WeComClient


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _message_or_404(db: Session, message_id: int) -> Message:
    message = db.get(Message, message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="Message not found")
    return message


def _ensure_customer_message(message: Message, detail: str) -> None:
    if message.sender_type != "customer":
        raise HTTPException(status_code=400, detail=detail)


def _ensure_message_has_media(message: Message) -> None:
    if not message.media_id:
        raise HTTPException(status_code=404, detail="Message has no media")


async def _fetch_wecom_media(
    media_id: str,
    *,
    http_error_detail: str,
) -> tuple[bytes, str, str | None]:
    try:
        return await _admin_attr("WeComClient", WeComClient)().get_media(media_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=http_error_detail) from exc


def _media_response(content: bytes, content_type: str, filename: str | None) -> Response:
    headers = {"Cache-Control": "private, max-age=300"}
    if filename:
        headers["Content-Disposition"] = f'inline; filename="{filename}"'
    return Response(content=content, media_type=content_type, headers=headers)
