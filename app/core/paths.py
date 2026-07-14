from pathlib import Path

from app.core.config import settings


def data_path(*parts: str) -> Path:
    base = Path(settings.app_data_dir)
    return base.joinpath(*parts)


def runtime_data_path(*parts: str) -> Path:
    return data_path("runtime", *parts)


def read_json_path_candidates(name: str) -> list[Path]:
    return [runtime_data_path(name), data_path(name)]
