from collections import Counter

from app.api.routes.admin_dashboard_route_keys import _route_key


def _add_dashboard_route_count(
    route_counter: Counter[str],
    from_city: str | None,
    to_city: str | None,
) -> None:
    if route := _route_key(from_city, to_city):
        route_counter[route] += 1
