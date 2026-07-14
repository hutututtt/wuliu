import json
from datetime import UTC, datetime
from typing import Any

from app.core.paths import read_json_path_candidates, runtime_data_path

STORE_PATH = runtime_data_path("wecom_kf_event.json")
LEGACY_STORE_PATHS = read_json_path_candidates("wecom_kf_event.json")


def save_latest_kf_event(payload: dict[str, Any]) -> None:
    token = _get_payload_value(payload, "Token")
    open_kfid = _get_payload_value(payload, "OpenKfId")
    if not token and not open_kfid:
        return

    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STORE_PATH.write_text(
        json.dumps(
            {
                "token": token,
                "open_kfid": open_kfid,
                "saved_at": datetime.now(UTC).isoformat(),
                "raw_event": payload,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def load_latest_kf_event() -> dict[str, Any]:
    for path in [STORE_PATH, *LEGACY_STORE_PATHS]:
        if not path.exists():
            continue
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            return {}
    return {}


def _get_payload_value(payload: dict[str, Any], key: str) -> Any:
    normalized_key = key.lower().replace("_", "")
    for payload_key, payload_value in payload.items():
        if payload_key.lower().replace("_", "") == normalized_key:
            return payload_value
    return None
