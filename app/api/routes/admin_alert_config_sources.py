from app.api.routes.admin_alert_models import _alert_item
from app.api.routes.admin_models import AlertItem


def _append_security_alerts(current_settings, alerts: list[AlertItem]) -> None:
    if current_settings.admin_password:
        return
    alerts.append(
        _alert_item(
            "admin_auth_missing",
            "后台登录保护未配置",
            "critical",
            "公网安全",
            "未配置 ADMIN_PASSWORD，公网部署前必须设置后台登录密码。",
            next_step="设置 ADMIN_USERNAME/ADMIN_PASSWORD 并重启服务。",
            command="ADMIN_PASSWORD=换成强密码",
        )
    )


def _append_wecom_config_alerts(current_settings, alerts: list[AlertItem]) -> None:
    missing_wecom = [
        name
        for name, configured in (
            ("WECOM_CORP_ID", current_settings.wecom_corp_id),
            ("WECOM_KF_SECRET", current_settings.wecom_kf_secret),
            ("WECOM_TOKEN", current_settings.wecom_token),
            ("WECOM_ENCODING_AES_KEY", current_settings.wecom_encoding_aes_key),
        )
        if not configured
    ]
    if not missing_wecom:
        return
    alerts.append(
        _alert_item(
            "wecom_config_missing",
            "企业微信配置缺失",
            "critical",
            "企业微信",
            f"缺少 {', '.join(missing_wecom)}，回调和客服同步无法完整工作。",
            next_step="补齐企业微信配置后重启服务，再到企业微信后台重新验证回调。",
        )
    )
