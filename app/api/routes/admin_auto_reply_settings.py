from fastapi import APIRouter

from app.api.routes.admin_auto_reply_env_settings import (
    _env_bool,
    _env_value,
    _parse_env_assignment,
    _parse_env_assignment_value,
    _settings,
    _write_env_value,
)
from app.api.routes.admin_auto_reply_setting_results import _auto_reply_setting_read
from app.api.routes.admin_models import AutoReplySettingRead, AutoReplySettingUpdate

router = APIRouter()


@router.get("/settings/auto-reply", response_model=AutoReplySettingRead)
def get_auto_reply_setting() -> AutoReplySettingRead:
    current_settings = _settings()
    service_window = _env_value("AUTO_REPLY_SERVICE_WINDOW")
    service_timezone = _env_value("AUTO_REPLY_SERVICE_TIMEZONE")
    return _auto_reply_setting_read(
        enabled=_env_bool(
            "AUTO_REPLY_MISSING_SESSION",
            current_settings.auto_reply_missing_session,
        ),
        scan_interval_seconds=current_settings.auto_reply_scan_interval_seconds,
        service_window=(
            service_window
            if service_window is not None
            else current_settings.auto_reply_service_window
        ),
        service_timezone=(
            service_timezone
            if service_timezone
            else current_settings.auto_reply_service_timezone or "Asia/Shanghai"
        ),
    )


@router.patch("/settings/auto-reply", response_model=AutoReplySettingRead)
def update_auto_reply_setting(payload: AutoReplySettingUpdate) -> AutoReplySettingRead:
    current_settings = _settings()
    _write_env_value("AUTO_REPLY_MISSING_SESSION", "true" if payload.enabled else "false")
    current_settings.auto_reply_missing_session = payload.enabled
    if payload.service_window is not None:
        service_window = payload.service_window.strip()
        _write_env_value("AUTO_REPLY_SERVICE_WINDOW", service_window)
        current_settings.auto_reply_service_window = service_window
    if payload.service_timezone is not None:
        service_timezone = payload.service_timezone.strip() or "Asia/Shanghai"
        _write_env_value("AUTO_REPLY_SERVICE_TIMEZONE", service_timezone)
        current_settings.auto_reply_service_timezone = service_timezone
    return _auto_reply_setting_read(
        enabled=payload.enabled,
        scan_interval_seconds=current_settings.auto_reply_scan_interval_seconds,
        service_window=current_settings.auto_reply_service_window,
        service_timezone=current_settings.auto_reply_service_timezone,
    )
