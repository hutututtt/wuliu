def _route_key(from_city: str | None, to_city: str | None) -> str | None:
    if not from_city or not to_city:
        return None
    origin = from_city.strip()
    destination = to_city.strip()
    if not origin or not destination:
        return None
    return f"{origin} → {destination}"
