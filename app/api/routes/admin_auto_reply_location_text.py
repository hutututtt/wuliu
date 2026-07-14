def _location_text(city: str | None, address: str | None) -> str | None:
    address_text = str(address or "").strip()
    city_text = str(city or "").strip()
    return address_text or city_text or None
