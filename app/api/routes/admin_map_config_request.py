from fastapi import Request

from app.core.config import settings


def _request_public_base_url(request: Request) -> str:
    configured = settings.public_base_url.strip().rstrip("/")
    if configured:
        return configured
    forwarded_proto = request.headers.get("x-forwarded-proto")
    forwarded_host = request.headers.get("x-forwarded-host")
    if forwarded_host:
        scheme = forwarded_proto or request.url.scheme
        return f"{scheme}://{forwarded_host.split(',')[0].strip()}".rstrip("/")
    return str(request.base_url).rstrip("/")
