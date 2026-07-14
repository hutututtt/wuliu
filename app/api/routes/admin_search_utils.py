def search_terms(value: str | None) -> list[str]:
    return [term for term in (value or "").split() if term]
