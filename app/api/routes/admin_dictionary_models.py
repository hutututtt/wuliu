from pydantic import BaseModel, Field


class DictionaryRead(BaseModel):
    name: str
    label: str
    words: list[str]
    count: int


class DictionaryUpdate(BaseModel):
    words: list[str] = Field(default_factory=list, max_length=10000)
