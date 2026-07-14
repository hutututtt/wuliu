import math
from decimal import Decimal

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import GeoPoint, GeoRoute

OFFLINE_POINTS: dict[str, tuple[float, float]] = {
    "北京": (116.4074, 39.9042),
    "天津": (117.2000, 39.0842),
    "上海": (121.4737, 31.2304),
    "重庆": (106.5516, 29.5630),
    "广州": (113.2644, 23.1291),
    "深圳": (114.0579, 22.5431),
    "石家庄": (114.5149, 38.0428),
    "济南": (117.1201, 36.6512),
    "青岛": (120.3826, 36.0671),
    "南京": (118.7969, 32.0603),
    "苏州": (120.5853, 31.2989),
    "杭州": (120.1551, 30.2741),
    "宁波": (121.5503, 29.8739),
    "合肥": (117.2272, 31.8206),
    "武汉": (114.3055, 30.5928),
    "长沙": (112.9388, 28.2282),
    "南昌": (115.8582, 28.6829),
    "福州": (119.2965, 26.0745),
    "厦门": (118.0894, 24.4798),
    "南宁": (108.3669, 22.8170),
    "海口": (110.1983, 20.0440),
    "成都": (104.0665, 30.5723),
    "贵阳": (106.6302, 26.6470),
    "昆明": (102.8329, 24.8801),
    "拉萨": (91.1409, 29.6456),
    "郑州": (113.6254, 34.7466),
    "周口": (114.6969, 33.6258),
    "河南周口": (114.6969, 33.6258),
    "西安": (108.9398, 34.3416),
    "兰州": (103.8343, 36.0611),
    "西宁": (101.7782, 36.6171),
    "银川": (106.2309, 38.4872),
    "乌鲁木齐": (87.6168, 43.8256),
    "沈阳": (123.4315, 41.8057),
    "大连": (121.6147, 38.9140),
    "长春": (125.3235, 43.8171),
    "哈尔滨": (126.5349, 45.8038),
    "太原": (112.5489, 37.8706),
    "临汾": (111.5190, 36.0880),
    "翼城": (111.7189, 35.7386),
    "曲沃": (111.4757, 35.6412),
    "侯马": (111.3713, 35.6191),
    "运城": (111.0075, 35.0264),
    "晋城": (112.8513, 35.4913),
    "长治": (113.1163, 36.1954),
    "内蒙": (111.6708, 40.8183),
    "内蒙古": (111.6708, 40.8183),
    "呼和浩特": (111.6708, 40.8183),
    "包头": (109.8404, 40.6574),
    "鄂尔多斯": (109.7813, 39.6083),
}


class GeoService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def point(self, query: str | None, *, allow_remote: bool = True) -> tuple[float, float] | None:
        geo_point = self.geocode(query, allow_remote=allow_remote)
        if not geo_point:
            return None
        return float(geo_point.longitude), float(geo_point.latitude)

    def geocode(self, query: str | None, *, allow_remote: bool = True) -> GeoPoint | None:
        normalized = self.normalize(query)
        if not normalized:
            return None
        precise_query = self._looks_like_precise_query(normalized)

        existing = self.db.scalar(
            select(GeoPoint).where(GeoPoint.normalized_query == normalized).limit(1)
        )
        if existing:
            if (
                allow_remote
                and settings.amap_web_key
                and existing.source == "offline"
                and precise_query
            ):
                try:
                    if amap_point := self._amap_geocode(query or normalized):
                        return self._update_point(existing, query or normalized, amap_point, "amap")
                except httpx.HTTPError:
                    return existing
            return existing

        if not precise_query and (offline := self._offline_point(normalized)):
            return self._store_point(query or normalized, normalized, offline, "offline")

        if allow_remote and settings.amap_web_key:
            try:
                if amap_point := self._amap_geocode(query or normalized):
                    return self._store_point(query or normalized, normalized, amap_point, "amap")
            except httpx.HTTPError:
                return None

        if offline := self._offline_point(normalized):
            return self._store_point(query or normalized, normalized, offline, "offline")

        return None

    def distance_km(self, left: str | None, right: str | None) -> float | None:
        left_point = self.point(left)
        right_point = self.point(right)
        if not left_point or not right_point:
            return None
        return haversine_km(
            left_point[0],
            left_point[1],
            right_point[0],
            right_point[1],
        )

    def driving_route(self, origin: str | None, destination: str | None) -> GeoRoute | None:
        origin_normalized = self.normalize(origin)
        destination_normalized = self.normalize(destination)
        if not origin_normalized or not destination_normalized:
            return None
        route_key = self._route_key(origin_normalized, destination_normalized)
        existing = self.db.scalar(
            select(GeoRoute).where(GeoRoute.route_key == route_key).limit(1)
        )
        if existing:
            return existing

        origin_point = self.point(origin)
        destination_point = self.point(destination)
        if not origin_point or not destination_point:
            return None

        if settings.amap_web_key:
            try:
                if amap_route := self._amap_driving_route(origin_point, destination_point):
                    return self._store_route(
                        route_key,
                        origin or origin_normalized,
                        destination or destination_normalized,
                        amap_route["distance_km"],
                        amap_route.get("duration_minutes"),
                        "amap_driving",
                    )
            except httpx.HTTPError:
                pass

        straight_distance = haversine_km(
            origin_point[0],
            origin_point[1],
            destination_point[0],
            destination_point[1],
        )
        return self._store_route(
            route_key,
            origin or origin_normalized,
            destination or destination_normalized,
            road_distance_estimate_km(straight_distance),
            None,
            "estimated",
        )

    def driving_distance_km(self, origin: str | None, destination: str | None) -> float | None:
        route = self.driving_route(origin, destination)
        return float(route.distance_km) if route else None

    def route_metrics(
        self, origin: str | None, destination: str | None
    ) -> dict[str, float] | None:
        origin_point = self.point(origin)
        destination_point = self.point(destination)
        if not origin_point or not destination_point:
            return None
        origin_geo = self.geocode(origin, allow_remote=False)
        destination_geo = self.geocode(destination, allow_remote=False)
        straight_distance = haversine_km(
            origin_point[0],
            origin_point[1],
            destination_point[0],
            destination_point[1],
        )
        route = self.driving_route(origin, destination)
        return {
            "distance_km": float(route.distance_km) if route else straight_distance,
            "straight_distance_km": straight_distance,
            "distance_source": route.source if route else "straight",
            "duration_minutes": float(route.duration_minutes)
            if route and route.duration_minutes is not None
            else None,
            "bearing_degree": bearing_degrees(
                origin_point[0],
                origin_point[1],
                destination_point[0],
                destination_point[1],
            ),
            "origin_lng": origin_point[0],
            "origin_lat": origin_point[1],
            "destination_lng": destination_point[0],
            "destination_lat": destination_point[1],
            "origin_source": origin_geo.source if origin_geo else None,
            "destination_source": destination_geo.source if destination_geo else None,
        }

    def route_segment_metrics(
        self, origin: str | None, destination: str | None, point: str | None
    ) -> dict[str, float] | None:
        origin_point = self.point(origin)
        destination_point = self.point(destination)
        target_point = self.point(point)
        if not origin_point or not destination_point or not target_point:
            return None
        return point_to_segment_metrics(
            origin_point[0],
            origin_point[1],
            destination_point[0],
            destination_point[1],
            target_point[0],
            target_point[1],
        )

    def route_detour_metrics(
        self,
        driver_origin: str | None,
        driver_destination: str | None,
        cargo_origin: str | None,
        cargo_destination: str | None,
    ) -> dict[str, float | str | None] | None:
        if not (
            self.normalize(driver_origin)
            and self.normalize(driver_destination)
            and self.normalize(cargo_origin)
            and self.normalize(cargo_destination)
        ):
            return None

        direct_route = self.driving_route(driver_origin, driver_destination)
        pickup_route = self.driving_route(driver_origin, cargo_origin)
        cargo_route = self.driving_route(cargo_origin, cargo_destination)
        finish_route = self.driving_route(cargo_destination, driver_destination)
        if not (direct_route and pickup_route and cargo_route and finish_route):
            return None

        direct_distance = float(direct_route.distance_km)
        combined_distance = (
            float(pickup_route.distance_km)
            + float(cargo_route.distance_km)
            + float(finish_route.distance_km)
        )
        detour_distance = max(0.0, combined_distance - direct_distance)
        detour_ratio = detour_distance / direct_distance if direct_distance > 0 else None
        return {
            "direct_driver_route_km": direct_distance,
            "with_cargo_route_km": combined_distance,
            "pickup_leg_km": float(pickup_route.distance_km),
            "cargo_leg_km": float(cargo_route.distance_km),
            "finish_leg_km": float(finish_route.distance_km),
            "detour_km": detour_distance,
            "detour_ratio": detour_ratio,
            "direct_source": direct_route.source,
            "pickup_source": pickup_route.source,
            "cargo_source": cargo_route.source,
            "finish_source": finish_route.source,
        }

    def upsert_manual_point(self, query: str, longitude: float, latitude: float) -> GeoPoint:
        normalized = self.normalize(query)
        if not normalized:
            raise ValueError("Geo query cannot be empty")
        existing = self.db.scalar(
            select(GeoPoint).where(GeoPoint.normalized_query == normalized).limit(1)
        )
        if existing:
            coordinates_changed = self._coordinates_changed(existing, longitude, latitude)
            existing.query = query
            existing.longitude = Decimal(str(longitude))
            existing.latitude = Decimal(str(latitude))
            existing.source = "manual"
            if coordinates_changed:
                self.invalidate_routes_for_location(normalized)
            return existing
        return self._store_point(query, normalized, (longitude, latitude), "manual")

    def invalidate_routes_for_location(self, location: str | None) -> int:
        normalized = self.normalize(location)
        if not normalized:
            return 0
        return (
            self.db.query(GeoRoute)
            .filter(
                (GeoRoute.route_key == normalized)
                | GeoRoute.route_key.startswith(f"{normalized}->")
                | GeoRoute.route_key.endswith(f"->{normalized}")
            )
            .delete(synchronize_session=False)
        )

    def _offline_point(self, normalized: str) -> tuple[float, float] | None:
        if normalized in OFFLINE_POINTS:
            return OFFLINE_POINTS[normalized]
        for city, point in OFFLINE_POINTS.items():
            if city in normalized or normalized in city:
                return point
        return None

    def _store_point(
        self,
        query: str,
        normalized: str,
        point: tuple[float, float],
        source: str,
    ) -> GeoPoint:
        item = GeoPoint(
            query=query,
            normalized_query=normalized,
            longitude=Decimal(str(point[0])),
            latitude=Decimal(str(point[1])),
            source=source,
        )
        self.db.add(item)
        self.db.flush()
        return item

    def _update_point(
        self,
        item: GeoPoint,
        query: str,
        point: tuple[float, float],
        source: str,
    ) -> GeoPoint:
        coordinates_changed = self._coordinates_changed(item, point[0], point[1])
        item.query = query
        item.longitude = Decimal(str(point[0]))
        item.latitude = Decimal(str(point[1]))
        item.source = source
        if coordinates_changed:
            self.invalidate_routes_for_location(item.normalized_query)
        self.db.flush()
        return item

    def _store_route(
        self,
        route_key: str,
        origin_query: str,
        destination_query: str,
        distance_km: float,
        duration_minutes: float | None,
        source: str,
    ) -> GeoRoute:
        item = GeoRoute(
            route_key=route_key,
            origin_query=origin_query,
            destination_query=destination_query,
            distance_km=Decimal(str(round(distance_km, 2))),
            duration_minutes=Decimal(str(round(duration_minutes, 2)))
            if duration_minutes is not None
            else None,
            source=source,
        )
        self.db.add(item)
        self.db.flush()
        return item

    def _amap_geocode(self, query: str) -> tuple[float, float] | None:
        response = httpx.get(
            "https://restapi.amap.com/v3/geocode/geo",
            params={"key": settings.amap_web_key, "address": query},
            timeout=6,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("status") != "1" or not payload.get("geocodes"):
            return None
        location = payload["geocodes"][0].get("location")
        if not location or "," not in location:
            return None
        lng, lat = location.split(",", 1)
        return float(lng), float(lat)

    def _amap_driving_route(
        self,
        origin_point: tuple[float, float],
        destination_point: tuple[float, float],
    ) -> dict[str, float] | None:
        response = httpx.get(
            "https://restapi.amap.com/v3/direction/driving",
            params={
                "key": settings.amap_web_key,
                "origin": f"{origin_point[0]},{origin_point[1]}",
                "destination": f"{destination_point[0]},{destination_point[1]}",
                "extensions": "base",
            },
            timeout=6,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("status") != "1":
            return None
        paths = (payload.get("route") or {}).get("paths") or []
        if not paths:
            return None
        path = paths[0]
        distance_m = float(path.get("distance") or 0)
        if distance_m <= 0:
            return None
        duration_seconds = float(path.get("duration") or 0)
        return {
            "distance_km": distance_m / 1000,
            "duration_minutes": duration_seconds / 60 if duration_seconds > 0 else None,
        }

    @staticmethod
    def _route_key(origin: str, destination: str) -> str:
        return f"{origin}->{destination}"

    @staticmethod
    def _coordinates_changed(point: GeoPoint, longitude: float, latitude: float) -> bool:
        return round(float(point.longitude), 6) != round(longitude, 6) or round(
            float(point.latitude), 6
        ) != round(latitude, 6)

    @staticmethod
    def normalize(value: str | None) -> str:
        text = str(value or "").strip()
        text = "".join(text.split())
        for suffix in ("省", "市", "县", "区", "镇", "乡"):
            text = text.replace(suffix, "")
        return text

    @staticmethod
    def _looks_like_precise_query(normalized: str) -> bool:
        return any(
            city != normalized and city in normalized and len(normalized) > len(city) + 1
            for city in OFFLINE_POINTS
        )


def haversine_km(left_lng: float, left_lat: float, right_lng: float, right_lat: float) -> float:
    radius_km = 6371.0088
    left_phi = math.radians(left_lat)
    right_phi = math.radians(right_lat)
    delta_phi = math.radians(right_lat - left_lat)
    delta_lambda = math.radians(right_lng - left_lng)
    value = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(left_phi) * math.cos(right_phi) * math.sin(delta_lambda / 2) ** 2
    )
    return radius_km * 2 * math.atan2(math.sqrt(value), math.sqrt(1 - value))


def road_distance_estimate_km(straight_distance_km: float) -> float:
    if straight_distance_km <= 80:
        factor = 1.28
    elif straight_distance_km <= 350:
        factor = 1.22
    else:
        factor = 1.16
    return straight_distance_km * factor


def bearing_degrees(
    left_lng: float, left_lat: float, right_lng: float, right_lat: float
) -> float:
    left_phi = math.radians(left_lat)
    right_phi = math.radians(right_lat)
    delta_lambda = math.radians(right_lng - left_lng)
    x = math.sin(delta_lambda) * math.cos(right_phi)
    y = math.cos(left_phi) * math.sin(right_phi) - math.sin(left_phi) * math.cos(
        right_phi
    ) * math.cos(delta_lambda)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def bearing_delta_degrees(left: float, right: float) -> float:
    return abs((left - right + 180) % 360 - 180)


def point_to_segment_metrics(
    origin_lng: float,
    origin_lat: float,
    destination_lng: float,
    destination_lat: float,
    point_lng: float,
    point_lat: float,
) -> dict[str, float]:
    radius_km = 6371.0088
    ref_lat = math.radians((origin_lat + destination_lat + point_lat) / 3)

    def project(lng: float, lat: float) -> tuple[float, float]:
        return (
            radius_km * math.radians(lng) * math.cos(ref_lat),
            radius_km * math.radians(lat),
        )

    origin_x, origin_y = project(origin_lng, origin_lat)
    destination_x, destination_y = project(destination_lng, destination_lat)
    point_x, point_y = project(point_lng, point_lat)
    segment_x = destination_x - origin_x
    segment_y = destination_y - origin_y
    segment_length_sq = segment_x * segment_x + segment_y * segment_y
    if segment_length_sq == 0:
        return {
            "off_route_km": haversine_km(origin_lng, origin_lat, point_lng, point_lat),
            "position_ratio": 0.0,
        }

    ratio = (
        (point_x - origin_x) * segment_x + (point_y - origin_y) * segment_y
    ) / segment_length_sq
    clamped_ratio = max(0.0, min(1.0, ratio))
    nearest_x = origin_x + clamped_ratio * segment_x
    nearest_y = origin_y + clamped_ratio * segment_y
    off_route_km = math.hypot(point_x - nearest_x, point_y - nearest_y)
    return {"off_route_km": off_route_km, "position_ratio": ratio}
