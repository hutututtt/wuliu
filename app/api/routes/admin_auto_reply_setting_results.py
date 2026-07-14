from app.api.routes.admin_models import AutoReplySettingRead


def _auto_reply_setting_read(
    *,
    enabled: bool,
    scan_interval_seconds: int,
    service_window: str,
    service_timezone: str,
) -> AutoReplySettingRead:
    return AutoReplySettingRead(
        enabled=enabled,
        scan_interval_seconds=scan_interval_seconds,
        service_window=service_window,
        service_timezone=service_timezone,
    )
