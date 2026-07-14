from typing import Any

from app.services.wecom_audit_store import load_latest_audit_sync
from app.services.wecom_sync_store import load_latest_kf_sync


def _latest_runtime_health_syncs() -> tuple[dict[str, Any], dict[str, Any]]:
    return load_latest_kf_sync(), load_latest_audit_sync()
