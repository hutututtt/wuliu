import sys
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from app.api.routes.admin_constants import ALLOWED_AVATAR_HOST_SUFFIXES

router = APIRouter()


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


@router.get("/avatar")
def proxy_avatar(url: str = Query(..., min_length=8)) -> Response:
    parsed = urlparse(url)
    hostname = parsed.hostname or ""
    allowed_suffixes = _admin_attr("ALLOWED_AVATAR_HOST_SUFFIXES", ALLOWED_AVATAR_HOST_SUFFIXES)
    if parsed.scheme not in {"http", "https"} or not any(
        hostname == suffix or hostname.endswith(f".{suffix}")
        for suffix in allowed_suffixes
    ):
        raise HTTPException(status_code=400, detail="Unsupported avatar URL")

    httpx_module = _admin_attr("httpx", httpx)
    try:
        with httpx_module.Client(timeout=8, follow_redirects=True) as client:
            upstream = client.get(url)
            upstream.raise_for_status()
    except httpx_module.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Avatar fetch failed") from exc

    content_type = upstream.headers.get("content-type", "image/jpeg")
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Avatar URL is not an image")
    return Response(
        content=upstream.content,
        media_type=content_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )
