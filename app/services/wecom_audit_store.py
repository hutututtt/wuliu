import json
from typing import Any

from app.core.paths import read_json_path_candidates, runtime_data_path

STORE_PATH = runtime_data_path("latest_wecom_audit_sync.json")
LEGACY_STORE_PATHS = read_json_path_candidates("latest_wecom_audit_sync.json")


def save_latest_audit_sync(payload: dict[str, Any]) -> None:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STORE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2))


def load_latest_audit_sync() -> dict[str, Any]:
    for path in [STORE_PATH, *LEGACY_STORE_PATHS]:
        if not path.exists():
            continue
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            return {}
    return {}
