from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Cargo, Driver, MatchRecord, Vehicle
from app.services.matching_service import mark_match_superseded
from app.services.message_classifier import MessageClassifier

ACTIVE_CARGO_STATUSES = ("new", "collecting", "pending_match", "matched")
ACTIVE_VEHICLE_STATUSES = ("available", "offline")
ACTIVE_MATCH_STATUSES = ("recommended", "confirmed")


class DispatchDedupeService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def cleanup(self, *, commit: bool = True) -> dict[str, int]:
        result = {
            "cargo_closed": 0,
            "drivers_closed": 0,
            "matches_closed": 0,
            "matches_merged": 0,
            "stale_matches_closed": 0,
        }
        result["cargo_closed"] = self.close_duplicate_cargo()
        result["drivers_closed"] = self.close_duplicate_drivers()
        stale_result = self.close_stale_matches()
        result["stale_matches_closed"] = stale_result
        result["matches_closed"] += stale_result
        merged_result = self.close_duplicate_matches()
        result["matches_merged"] = merged_result
        result["matches_closed"] += merged_result
        if commit:
            self.db.commit()
        return result

    def close_duplicate_cargo(self) -> int:
        cargos = self.db.scalars(
            select(Cargo)
            .where(Cargo.status.in_(ACTIVE_CARGO_STATUSES))
            .order_by(Cargo.customer_id.asc(), Cargo.created_at.asc(), Cargo.id.asc())
        ).all()
        groups: dict[tuple[Any, ...], list[Cargo]] = defaultdict(list)
        for cargo in cargos:
            key = self._cargo_key(cargo)
            if key is None:
                continue
            groups[key].append(cargo)

        closed = 0
        for duplicates in groups.values():
            if len(duplicates) < 2:
                continue
            keeper = self._pick_cargo_keeper(duplicates)
            for cargo in duplicates:
                if cargo.id == keeper.id:
                    continue
                self._move_matches(cargo.id, keeper.id)
                cargo.status = "cancelled"
                cargo.remark = self._append_remark(
                    cargo.remark,
                    f"系统去重：与货源#{keeper.id}重复，已关闭。",
                )
                closed += 1
        return closed

    def close_duplicate_drivers(self) -> int:
        drivers = self.db.scalars(
            select(Driver)
            .order_by(Driver.customer_id.asc(), Driver.created_at.asc(), Driver.id.asc())
        ).all()
        closed = 0
        closed_driver_ids: set[int] = set()
        for driver in drivers:
            if driver.id in closed_driver_ids:
                continue
            # 通过兼容性代理检查车辆状态
            duplicates = [
                item
                for item in drivers
                if item.id != driver.id
                and item.id not in closed_driver_ids
                and self._drivers_look_duplicate(driver, item)
            ]
            if not duplicates:
                continue
            keeper = self._pick_driver_keeper([driver, *duplicates])
            for duplicate in [driver, *duplicates]:
                if duplicate.id == keeper.id:
                    continue
                if duplicate.id in closed_driver_ids:
                    continue
                self._merge_driver(keeper, duplicate)
                self._move_driver_matches(duplicate.id, keeper.id)
                duplicate.remark = self._append_remark(
                    duplicate.remark,
                    f"系统去重：与车源#{keeper.id}重复，已下线。",
                )
                closed_driver_ids.add(duplicate.id)
                closed += 1
        return closed

    def close_stale_matches(self) -> int:
        matches = self.db.scalars(
            select(MatchRecord).where(MatchRecord.status.in_(ACTIVE_MATCH_STATUSES))
        ).all()
        closed = 0
        for match in matches:
            cargo = self.db.get(Cargo, match.cargo_id)
            vehicle = self.db.get(Vehicle, match.vehicle_id)
            if cargo is None or vehicle is None:
                self._close_match(match, "系统去重：货源或车辆不存在，关闭推荐。")
                closed += 1
                continue
            if cargo.status not in ACTIVE_CARGO_STATUSES:
                self._close_match(match, f"系统去重：货源#{cargo.id}已失效，关闭推荐。")
                closed += 1
                continue
            if match.status == "recommended" and vehicle.status != "available":
                self._close_match(match, f"系统去重：车辆#{vehicle.id}当前不可用，关闭推荐。")
                closed += 1
        return closed

    def close_duplicate_matches(self) -> int:
        matches = self.db.scalars(
            select(MatchRecord)
            .where(MatchRecord.status.in_(ACTIVE_MATCH_STATUSES))
            .order_by(MatchRecord.cargo_id.asc(), MatchRecord.vehicle_id.asc(), MatchRecord.id.asc())
        ).all()
        groups: dict[tuple[int, int], list[MatchRecord]] = defaultdict(list)
        for match in matches:
            groups[(match.cargo_id, match.vehicle_id)].append(match)

        closed = 0
        for duplicates in groups.values():
            if len(duplicates) < 2:
                continue
            keeper = self._pick_match_keeper(duplicates)
            for match in duplicates:
                if match.id == keeper.id:
                    continue
                self._merge_match_details(keeper, match)
                self._close_match(match, f"系统去重：与匹配#{keeper.id}重复，已关闭。")
                closed += 1
        return closed

    def _move_matches(self, old_cargo_id: int, new_cargo_id: int) -> None:
        matches = self.db.scalars(
            select(MatchRecord).where(
                MatchRecord.cargo_id == old_cargo_id,
                MatchRecord.status.in_(ACTIVE_MATCH_STATUSES),
            )
        ).all()
        for match in matches:
            existing = self.db.scalar(
                select(MatchRecord)
                .where(
                    MatchRecord.id != match.id,
                    MatchRecord.cargo_id == new_cargo_id,
                    MatchRecord.vehicle_id == match.vehicle_id,
                    MatchRecord.status.in_(ACTIVE_MATCH_STATUSES),
                )
                .limit(1)
            )
            if existing:
                self._merge_match_details(existing, match)
                self._close_match(match, f"系统去重：货源合并到#{new_cargo_id}，匹配重复关闭。")
            else:
                match.cargo_id = new_cargo_id
                match.reason = self._append_reason(
                    match.reason,
                    f"货源#{old_cargo_id}去重合并到#{new_cargo_id}",
                )

    def _move_driver_matches(self, old_driver_id: int, new_driver_id: int) -> None:
        old_vehicle_ids = [
            item
            for item in self.db.scalars(
                select(Vehicle.id).where(Vehicle.driver_id == old_driver_id)
            ).all()
        ]
        if not old_vehicle_ids:
            return
        keeper_vehicle = self.db.scalar(
            select(Vehicle)
            .where(Vehicle.driver_id == new_driver_id)
            .order_by(Vehicle.updated_at.desc(), Vehicle.id.desc())
            .limit(1)
        )
        if keeper_vehicle is None:
            keeper_vehicle = Vehicle(driver_id=new_driver_id, status="available")
            self.db.add(keeper_vehicle)
            self.db.flush()

        matches = self.db.scalars(
            select(MatchRecord).where(
                MatchRecord.vehicle_id.in_(old_vehicle_ids),
                MatchRecord.status.in_(ACTIVE_MATCH_STATUSES),
            )
        ).all()
        for match in matches:
            existing = self.db.scalar(
                select(MatchRecord)
                .where(
                    MatchRecord.id != match.id,
                    MatchRecord.cargo_id == match.cargo_id,
                    MatchRecord.vehicle_id == keeper_vehicle.id,
                    MatchRecord.status.in_(ACTIVE_MATCH_STATUSES),
                )
                .limit(1)
            )
            if existing:
                self._merge_match_details(existing, match)
                self._close_match(match, f"系统去重：车源合并到#{new_driver_id}，匹配重复关闭。")
            else:
                match.vehicle_id = keeper_vehicle.id
                match.reason = self._append_reason(
                    match.reason,
                    f"车源#{old_driver_id}去重合并到#{new_driver_id}",
                )

    @staticmethod
    def _cargo_key(cargo: Cargo) -> tuple[Any, ...] | None:
        identity = [
            _norm(cargo.from_city),
            _norm(cargo.from_address),
            _norm(cargo.to_city),
            _norm(cargo.to_address),
            _norm(cargo.goods_name),
            _number_key(cargo.weight_ton),
            _date_key(cargo.load_time),
        ]
        filled = sum(1 for item in identity if item not in (None, ""))
        if filled < 2:
            return None
        return (
            cargo.customer_id,
            identity[0] or identity[1],
            identity[2] or identity[3],
            identity[4],
            identity[5],
            identity[6],
        )

    @staticmethod
    def _driver_key(driver: Driver) -> tuple[Any, ...] | None:
        inferred = _infer_driver_locations(driver)
        from_value = _norm(driver.current_city) or _norm(inferred.get("from_city"))
        to_value = _norm(driver.target_city) or _norm(inferred.get("to_city"))
        truck_type = _norm(driver.truck_type) or _norm(inferred.get("truck_type"))
        truck_length = _norm(driver.truck_length) or _norm(inferred.get("truck_length"))
        plate = _norm(driver.plate_number)
        phone = _norm(driver.phone)
        identity = [from_value, to_value, truck_type, truck_length, plate, phone]
        if sum(1 for item in identity if item not in (None, "")) < 1:
            return None
        return (
            driver.customer_id,
            from_value,
            to_value,
            truck_type,
            truck_length,
            plate,
            phone,
        )

    @staticmethod
    def _drivers_look_duplicate(left: Driver, right: Driver) -> bool:
        left_key = DispatchDedupeService._driver_key(left)
        right_key = DispatchDedupeService._driver_key(right)
        if left_key is None or right_key is None or left_key[0] != right_key[0]:
            return False
        matched = 0
        for left_value, right_value in zip(left_key[1:], right_key[1:], strict=True):
            if left_value in (None, "") or right_value in (None, ""):
                continue
            if left_value != right_value:
                return False
            matched += 1
        return matched >= 1

    @staticmethod
    def _pick_cargo_keeper(items: list[Cargo]) -> Cargo:
        def score(item: Cargo) -> tuple[int, int, int, int]:
            status_rank = {"matched": 3, "pending_match": 2, "collecting": 1}.get(item.status, 0)
            completeness = sum(
                1
                for value in [
                    item.from_city,
                    item.from_address,
                    item.to_city,
                    item.to_address,
                    item.goods_name,
                    item.weight_ton,
                    item.truck_type_required,
                    item.truck_length_required,
                    item.load_time,
                ]
                if value not in (None, "")
            )
            timestamp = int((item.updated_at or item.created_at).timestamp())
            return (status_rank, completeness, timestamp, item.id)

        return max(items, key=score)

    @staticmethod
    def _pick_driver_keeper(items: list[Driver]) -> Driver:
        def score(item: Driver) -> tuple[int, int, int, int]:
            status_rank = {"available": 2, "offline": 1}.get(item.status, 0)
            completeness = sum(
                1
                for value in [
                    item.current_city,
                    item.current_address,
                    item.target_city,
                    item.target_address,
                    item.truck_type,
                    item.truck_length,
                    item.capacity_ton,
                    item.available_time,
                    item.phone,
                    item.plate_number,
                    item.driver_name,
                ]
                if value not in (None, "")
            )
            timestamp = int((item.updated_at or item.created_at).timestamp())
            return (status_rank, completeness, timestamp, item.id)

        return max(items, key=score)

    @staticmethod
    def _merge_driver(keeper: Driver, duplicate: Driver) -> None:
        for field in (
            "driver_name",
            "phone",
            "plate_number",
            "truck_type",
            "truck_length",
            "capacity_ton",
            "current_city",
            "current_address",
            "target_city",
            "target_address",
            "available_time",
        ):
            if getattr(keeper, field) in (None, "") and getattr(duplicate, field) not in (None, ""):
                setattr(keeper, field, getattr(duplicate, field))
        keeper.remark = DispatchDedupeService._append_remark(
            keeper.remark,
            f"系统去重：已合并车源#{duplicate.id}。",
        )
        DispatchDedupeService._mark_driver_offline(duplicate)

    @staticmethod
    def _mark_driver_offline(driver: Driver) -> None:
        if not driver.vehicles:
            driver.status = "offline"
            return
        for vehicle in driver.vehicles:
            vehicle.status = "offline"

    @staticmethod
    def _pick_match_keeper(items: list[MatchRecord]) -> MatchRecord:
        def score(item: MatchRecord) -> tuple[int, float, int, int]:
            status_rank = {"confirmed": 4, "recommended": 2}.get(item.status, 0)
            timestamp = int((item.updated_at or item.created_at).timestamp())
            return (status_rank, float(item.score or 0), timestamp, item.id)

        return max(items, key=score)

    def _merge_match_details(self, keeper: MatchRecord, duplicate: MatchRecord) -> None:
        if duplicate.score is not None and (
            keeper.score is None or Decimal(str(duplicate.score)) > Decimal(str(keeper.score))
        ):
            keeper.score = duplicate.score
        keeper_details = dict(keeper.details or {})
        duplicate_details = dict(duplicate.details or {})
        keeper_notices = dict(keeper_details.get("notices") or {})
        duplicate_notices = dict(duplicate_details.get("notices") or {})
        for target, notice in duplicate_notices.items():
            if target not in keeper_notices:
                keeper_notices[target] = notice
        if keeper_notices:
            keeper_details["notices"] = keeper_notices
        merged_ids = list(keeper_details.get("deduped_match_ids") or [])
        if duplicate.id not in merged_ids:
            merged_ids.append(duplicate.id)
        keeper_details["deduped_match_ids"] = merged_ids
        keeper.details = keeper_details
        keeper.reason = self._append_reason(keeper.reason, f"已合并重复匹配#{duplicate.id}")

    @staticmethod
    def _close_match(match: MatchRecord, reason: str) -> None:
        if match.status == "superseded":
            return
        mark_match_superseded(match, reason)
        details = dict(match.details or {})
        details["deduped_at"] = datetime.now(UTC).isoformat()
        details["dedupe_reason"] = reason
        match.details = details

    @staticmethod
    def _append_reason(current: str | None, value: str) -> str:
        if not current:
            return value
        if value in current:
            return current
        return f"{current}；{value}"

    @staticmethod
    def _append_remark(current: str | None, value: str) -> str:
        if not current:
            return value
        if value in current:
            return current
        return f"{current}\n{value}"


def _norm(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip().lower()
    if not text:
        return None
    return (
        text.replace(" ", "")
        .replace("　", "")
        .replace("市", "")
        .replace("区", "")
        .replace("县", "")
    )


def _infer_driver_locations(driver: Driver) -> dict[str, Any]:
    parts = [
        driver.truck_length,
        driver.truck_type,
        f"车在{driver.current_address}" if driver.current_address else None,
        f"去{driver.target_address}" if driver.target_address else None,
    ]
    text = " ".join(str(item) for item in parts if item)
    if not text:
        return {}
    result = MessageClassifier().classify(text)
    return result.parsed_result if result.classification == "driver" else {}


def _number_key(value: Any) -> str | None:
    if value in (None, ""):
        return None
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return str(value).strip()


def _date_key(value: Any) -> str | None:
    if value in (None, ""):
        return None
    if hasattr(value, "date"):
        return value.date().isoformat()
    return str(value)[:10]
