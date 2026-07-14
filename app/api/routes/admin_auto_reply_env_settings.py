import sys
from pathlib import Path
from typing import Any

from app.core.config import settings


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _settings():
    return _admin_attr("settings", settings)


def _parse_env_assignment_value(value: str) -> str:
    text = value.strip()
    if " #" in text:
        text = text.split(" #", 1)[0].rstrip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
        return text[1:-1]
    return text


def _parse_env_assignment(line: str) -> tuple[str, str] | None:
    text = line.strip()
    if not text or text.startswith("#"):
        return None
    if text.startswith("export "):
        text = text.removeprefix("export ").strip()
    key, separator, value = text.partition("=")
    if not separator:
        return None
    key = key.strip()
    if not key:
        return None
    return key, _parse_env_assignment_value(value)


def _env_value(name: str) -> str | None:
    current_settings = _settings()
    env_path = Path(str(current_settings.model_config.get("env_file") or ".env"))
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            assignment = _parse_env_assignment(line)
            if assignment and assignment[0] == name:
                return assignment[1]
    except OSError:
        pass
    return None


def _env_bool(name: str, default: bool) -> bool:
    value = _env_value(name)
    if value is not None:
        return value.lower() in {"1", "true", "yes", "on"}
    return default


def _write_env_value(name: str, value: str) -> None:
    current_settings = _settings()
    env_path = Path(str(current_settings.model_config.get("env_file") or ".env"))
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    updated = False
    next_lines = []
    for line in lines:
        assignment = _parse_env_assignment(line)
        if assignment and assignment[0] == name:
            next_lines.append(f"{name}={value}")
            updated = True
        else:
            next_lines.append(line)
    if not updated:
        next_lines.append(f"{name}={value}")
    env_path.write_text("\n".join(next_lines) + "\n", encoding="utf-8")
