from pathlib import Path

from fastapi import HTTPException

from app.api.routes.admin_constants import DICTIONARIES
from app.api.routes.admin_models import DictionaryRead


def _dictionary_config(name: str) -> dict:
    config = DICTIONARIES.get(name)
    if config is None:
        raise HTTPException(status_code=404, detail="Dictionary not found")
    return config


def _read_dictionary_words(path: Path, defaults: set[str]) -> list[str]:
    if path.exists():
        words = _clean_dictionary_words(path.read_text(encoding="utf-8").splitlines())
        if words:
            return words
    return sorted(defaults)


def _clean_dictionary_words(words: list[str]) -> list[str]:
    cleaned = []
    seen = set()
    for word in words:
        value = str(word).strip()
        if not value or value.startswith("#") or value in seen:
            continue
        if len(value) > 32:
            raise HTTPException(status_code=422, detail=f"Dictionary word is too long: {value}")
        cleaned.append(value)
        seen.add(value)
    return cleaned


def _dictionary_read(name: str, config: dict) -> DictionaryRead:
    words = _read_dictionary_words(config["path"], config["defaults"])
    return DictionaryRead(
        name=name,
        label=config["label"],
        words=words,
        count=len(words),
    )


def _dictionary_reads(configs: dict[str, dict]) -> dict[str, DictionaryRead]:
    return {name: _dictionary_read(name, config) for name, config in configs.items()}


def _save_dictionary_words(config: dict, words: list[str]) -> None:
    cleaned = _clean_dictionary_words(words)
    if not cleaned:
        raise HTTPException(status_code=422, detail="Dictionary cannot be empty")
    path = config["path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(cleaned) + "\n", encoding="utf-8")
    config["cache_clear"]()
