import base64
import secrets
from collections.abc import Awaitable, Callable

from fastapi import Request
from starlette.responses import Response

from app.core.config import settings

PROTECTED_PREFIXES = ("/admin", "/api/admin", "/api/wecom")
PUBLIC_PATHS = ("/api/wecom/callback",)
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", "0.0.0.0"}


async def admin_basic_auth_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    if not _needs_auth(request.url.path):
        return await call_next(request)
    if not settings.admin_password:
        if not _is_local_host(request.headers.get("host")):
            return Response(
                "Admin password is required for public access. Set ADMIN_PASSWORD and restart.",
                status_code=503,
            )
        return await call_next(request)
    if _is_authorized(request.headers.get("authorization")):
        return await call_next(request)
    return Response(
        "Authentication required",
        status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="Logistics Admin"'},
    )


def _needs_auth(path: str) -> bool:
    if path in PUBLIC_PATHS:
        return False
    return any(path == prefix or path.startswith(f"{prefix}/") for prefix in PROTECTED_PREFIXES)


def _is_local_host(host_header: str | None) -> bool:
    raw_host = (host_header or "").strip().lower()
    if raw_host.startswith("["):
        host = raw_host.split("]", 1)[0].strip("[]")
    else:
        host = raw_host.split(":", 1)[0]
    return host in LOCAL_HOSTS


def _is_authorized(header: str | None) -> bool:
    if not header or not header.startswith("Basic "):
        return False
    try:
        raw = base64.b64decode(header.removeprefix("Basic ").strip()).decode()
    except Exception:
        return False
    username, separator, password = raw.partition(":")
    if not separator:
        return False
    return secrets.compare_digest(username, settings.admin_username) and secrets.compare_digest(
        password,
        settings.admin_password,
    )
