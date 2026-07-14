from urllib.parse import urlparse

from fastapi import Request


def _map_config_request_host(public_base_url: str, request: Request) -> str:
    parsed = urlparse(public_base_url)
    return parsed.netloc or parsed.path or request.url.netloc


def _is_local_map_config_host(host: str) -> bool:
    return host.startswith(("127.0.0.1", "localhost", "0.0.0.0"))


def _map_config_callback_url(public_base_url: str) -> str:
    return f"{public_base_url}/api/wecom/callback"
