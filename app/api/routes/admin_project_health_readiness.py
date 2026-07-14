from typing import Any


def _project_health_wecom_configured(current_settings: Any) -> bool:
    return all(
        [
            current_settings.wecom_corp_id,
            current_settings.wecom_kf_secret,
            current_settings.wecom_token,
            current_settings.wecom_encoding_aes_key,
        ]
    )


def _project_health_ai_ready(current_settings: Any) -> bool:
    return bool(
        current_settings.ai_provider.lower() not in {"", "mock", "none"}
        and current_settings.ai_api_key
    )
