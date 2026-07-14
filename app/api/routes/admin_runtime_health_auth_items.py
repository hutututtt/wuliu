from app.api.routes.admin_models import RuntimeHealthItem
from app.api.routes.admin_runtime_checks import _runtime_health_item
from app.core.config import settings


def _admin_auth_health_item() -> RuntimeHealthItem:
    auth_ok = bool(settings.admin_password)
    return _runtime_health_item(
        "admin_auth",
        "后台登录保护",
        "ready" if auth_ok else "warning",
        "ok" if auth_ok else "warning",
        "后台登录保护已启用。"
        if auth_ok
        else "未配置 ADMIN_PASSWORD，本地可用但公网部署前必须设置。",
        detail="ADMIN_PASSWORD 已配置"
        if auth_ok
        else "设置 ADMIN_USERNAME/ADMIN_PASSWORD 后重启服务。",
        next_step=None if auth_ok else "公网访问前必须配置后台登录密码。",
        command=None if auth_ok else "ADMIN_PASSWORD=换成强密码",
    )
