import json
from typing import Any

from app.core.paths import read_json_path_candidates, runtime_data_path

STORE_PATH = runtime_data_path("latest_wecom_sync.json")
LEGACY_STORE_PATHS = read_json_path_candidates("latest_wecom_sync.json")


def save_latest_kf_sync(payload: dict[str, Any]) -> None:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    previous = load_latest_kf_sync()
    payload_to_save = dict(payload)
    if payload_to_save.get("status") == "ok":
        payload_to_save["last_success_at"] = payload_to_save.get("updated_at")
        payload_to_save["last_success_messages"] = payload_to_save.get("messages", 0)
    elif previous.get("last_success_at"):
        payload_to_save["last_success_at"] = previous.get("last_success_at")
        payload_to_save["last_success_messages"] = previous.get("last_success_messages", 0)
    STORE_PATH.write_text(json.dumps(payload_to_save, ensure_ascii=False, indent=2))


def load_latest_kf_sync() -> dict[str, Any]:
    for path in [STORE_PATH, *LEGACY_STORE_PATHS]:
        if not path.exists():
            continue
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            return {}
    return {}
