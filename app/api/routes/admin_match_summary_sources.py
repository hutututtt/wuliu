from typing import Any


def _match_summary_sources(
    pickup: dict[str, Any],
    destination: dict[str, Any],
    route_alignment: dict[str, Any],
) -> tuple[list[str], list[str]]:
    distance_sources = sorted(
        {
            str(source)
            for source in [
                pickup.get("distance_source"),
                destination.get("distance_source"),
                route_alignment.get("cargo_distance_source"),
                route_alignment.get("driver_distance_source"),
            ]
            if source
        }
    )
    coordinate_sources = sorted(
        {
            str(source)
            for source in [
                pickup.get("cargo_coordinate_source"),
                pickup.get("driver_coordinate_source"),
                destination.get("cargo_coordinate_source"),
                destination.get("driver_coordinate_source"),
                route_alignment.get("cargo_origin_source"),
                route_alignment.get("cargo_destination_source"),
                route_alignment.get("driver_origin_source"),
                route_alignment.get("driver_destination_source"),
            ]
            if source
        }
    )
    return distance_sources, coordinate_sources
