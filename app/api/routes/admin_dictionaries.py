from fastapi import APIRouter

from app.api.routes.admin_constants import DICTIONARIES
from app.api.routes.admin_dictionary_store import (
    _clean_dictionary_words,
    _dictionary_config,
    _dictionary_read,
    _dictionary_reads,
    _read_dictionary_words,
    _save_dictionary_words,
)
from app.api.routes.admin_models import DictionaryRead, DictionaryUpdate

router = APIRouter()


@router.get("/dictionaries", response_model=dict[str, DictionaryRead])
def list_dictionaries() -> dict[str, DictionaryRead]:
    return _dictionary_reads(DICTIONARIES)


@router.get("/dictionaries/{dictionary_name}", response_model=DictionaryRead)
def get_dictionary(dictionary_name: str) -> DictionaryRead:
    config = _dictionary_config(dictionary_name)
    return _dictionary_read(dictionary_name, config)


@router.put("/dictionaries/{dictionary_name}", response_model=DictionaryRead)
def update_dictionary(dictionary_name: str, payload: DictionaryUpdate) -> DictionaryRead:
    config = _dictionary_config(dictionary_name)
    _save_dictionary_words(config, payload.words)
    return _dictionary_read(dictionary_name, config)
