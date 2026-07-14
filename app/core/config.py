from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "物流企微后台"
    app_env: str = "local"
    app_debug: bool = True
    app_data_dir: str = "data"
    public_base_url: str = ""
    secret_key: str = Field(default="change-me")
    admin_username: str = "admin"
    admin_password: str = ""

    database_url: str = "sqlite:///./data/app.db"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    wecom_sync_interval_seconds: int = 30

    wecom_corp_id: str = ""
    wecom_kf_secret: str = ""
    wecom_token: str = ""
    wecom_encoding_aes_key: str = ""
    wecom_kf_link: str = ""
    auto_reply_missing_session: bool = False
    auto_reply_scan_interval_seconds: int = 300
    auto_reply_service_window: str = ""
    auto_reply_service_timezone: str = "Asia/Shanghai"
    wecom_audit_enabled: bool = False
    wecom_audit_secret: str = ""
    wecom_audit_private_key_path: str = ""
    wecom_audit_public_key_version: str = ""
    wecom_audit_sdk_path: str = ""
    wecom_audit_sample_path: str = "data/wecom_audit_sample.json"
    wecom_audit_sync_interval_seconds: int = 15
    wecom_group_sync_interval_seconds: int = 300
    wecom_contact_secret: str = ""

    amap_web_key: str = ""
    amap_js_key: str = ""
    amap_security_js_code: str = ""

    ai_provider: str = "mock"
    ai_api_key: str = ""
    ai_model: str = ""
    ai_cache_enabled: bool = True
    ai_cache_ttl_seconds: int = 30 * 24 * 60 * 60
    ai_cache_path: str = "data/ai_understanding_cache.json"
    ai_max_tokens: int = 800
    local_filter_enabled: bool = True
    local_filter_strategy: str = "hybrid"
    local_filter_model_path: str = "data/message_filter_model.json"
    local_filter_fasttext_model_path: str = "data/message_filter_fasttext.bin"
    local_filter_fasttext_confidence: float = 0.7
    local_filter_min_confidence: float = 0.65


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
