import sys
from typing import Any

from app.api.routes.admin_dashboard_percentages import _percent
from app.api.routes.admin_dashboard_route_keys import _route_key


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default
