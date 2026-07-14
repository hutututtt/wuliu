from typing import Any

from app.api.routes.admin_models import ProjectHealthItem
from app.api.routes.admin_project_health_presenters import _project_health_item


def _project_health_wecom_items(
    *,
    current_settings: Any,
    latest_sync: dict[str, Any],
    latest_audit_sync: dict[str, Any],
    total_messages: int,
    wecom_configured: bool,
) -> list[ProjectHealthItem]:
    return [
        _project_health_item(
            "wecom_config",
            "企业微信接入",
            "ready" if wecom_configured else "missing",
            "ok" if wecom_configured else "danger",
            "回调、客服 Secret、Token、AESKey 已配置。"
            if current_settings.wecom_corp_id and current_settings.wecom_kf_secret
            else "企业微信核心配置不完整。",
            next_step=None
            if current_settings.wecom_corp_id and current_settings.wecom_kf_secret
            else "补齐 WECOM_CORP_ID、WECOM_KF_SECRET、WECOM_TOKEN、WECOM_ENCODING_AES_KEY。",
            priority=100,
        ),
        _project_health_item(
            "wecom_sync",
            "消息同步",
            "ready" if latest_sync.get("status") == "ok" else "warning",
            "ok" if latest_sync.get("status") == "ok" else "warning",
            (
                f"最近同步状态：{latest_sync.get('status') or '未同步'}，"
                f"累计消息 {total_messages} 条。"
            ),
            next_step=None
            if latest_sync.get("status") == "ok"
            else "检查企业微信可信 IP、客服权限、最新 token，并让客户再发一条消息触发同步。",
            priority=95,
        ),
        _project_health_item(
            "wecom_audit",
            "会话存档",
            "ready" if latest_audit_sync.get("status") == "ok" else "warning",
            "ok" if latest_audit_sync.get("status") == "ok" else "warning",
            (
                f"会话存档最近同步状态：{latest_audit_sync.get('status') or '未同步'}，"
                f"last_seq={latest_audit_sync.get('last_seq', 0)}。"
            ),
            next_step=None
            if latest_audit_sync.get("status") == "ok"
            else "开通会话存档后配置 Secret、私钥、可信 IP；当前可用样例文件测试入库。",
            priority=94,
        ),
    ]
