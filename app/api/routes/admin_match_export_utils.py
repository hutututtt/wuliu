import sys
from typing import Any


def _query_value(value, default=None):
    return default if value.__class__.__module__ == "fastapi.params" else value


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default
