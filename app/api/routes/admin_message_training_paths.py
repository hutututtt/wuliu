import json
import sys
from pathlib import Path
from typing import Any

from app.api.routes.admin_constants import REAL_MESSAGE_FILTER_DATASET_PATH
from app.core.config import settings
from app.services.local_message_filter import DEFAULT_REPORT_PATH


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _admin_settings():
    return _admin_attr("settings", settings)


def _message_filter_paths() -> tuple[Path, Path, Path, Path]:
    current_settings = _admin_settings()
    report_path = _admin_attr("DEFAULT_REPORT_PATH", DEFAULT_REPORT_PATH)
    dataset_path = _admin_attr("REAL_MESSAGE_FILTER_DATASET_PATH", REAL_MESSAGE_FILTER_DATASET_PATH)
    return (
        Path(current_settings.local_filter_model_path),
        Path(current_settings.local_filter_fasttext_model_path),
        Path(report_path),
        Path(dataset_path),
    )


def _load_training_report(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}
