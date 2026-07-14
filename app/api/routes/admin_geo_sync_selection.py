def _unique_location_texts(locations: list[str]) -> list[str]:
    seen: set[str] = set()
    unique_locations: list[str] = []
    for location in locations:
        text = str(location or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        unique_locations.append(text)
    return unique_locations
