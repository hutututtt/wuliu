from app.api.routes.admin_models import RuntimeHealthItem
from app.api.routes.admin_runtime_checks import _runtime_health_item
from app.core.config import settings


def _wecom_sync_health_item(latest_sync: dict) -> RuntimeHealthItem:
    sync_status = latest_sync.get("status") or "unknown"
    sync_ok = sync_status == "ok"
    return _runtime_health_item(
        "wecom_sync",
        "企微同步",
        "ready" if sync_ok else "warning",
        "ok" if sync_ok else "warning",
        "最近一次企微同步成功。" if sync_ok else f"最近一次企微同步状态：{sync_status}。",
        detail=latest_sync.get("message")
        or latest_sync.get("error")
        or latest_sync.get("updated_at"),
        next_step=None
        if sync_ok
        else (
            "如果错误包含 not allow to access from your ip，把提示里的 from ip "
            "加到企业微信可信 IP；然后让客户再发一条消息或手动同步。"
        ),
        command=None if sync_ok else "curl -X POST http://127.0.0.1:8000/api/wecom/kf/sync",
    )


def _wecom_audit_health_item(latest_audit_sync: dict) -> RuntimeHealthItem:
    audit_status = latest_audit_sync.get("status") or "unknown"
    audit_ok = audit_status == "ok"
    audit_configured = bool(settings.wecom_audit_secret or settings.wecom_audit_sample_path)
    return _runtime_health_item(
        "wecom_audit_sync",
        "会话存档同步",
        "ready" if audit_ok else "warning",
        "ok" if audit_ok else "warning",
        "最近一次会话存档同步成功。"
        if audit_ok
        else f"最近一次会话存档同步状态：{audit_status}。",
        detail=latest_audit_sync.get("error")
        or latest_audit_sync.get("updated_at")
        or ("已配置样例文件/Secret" if audit_configured else "未配置会话存档。"),
        next_step=None
        if audit_ok
        else "先用 /api/wecom/audit/sync 测样例；开通后补 WECOM_AUDIT_SECRET、私钥和可信 IP。",
        command=None
        if audit_ok
        else "curl -X POST http://127.0.0.1:8000/api/wecom/audit/sync",
    )
