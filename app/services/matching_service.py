import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, case, or_, select
from sqlalchemy.orm import Session, object_session

from app.models import Cargo, Customer, Driver, FollowUp, Vehicle, MatchRecord
from app.services.geo_service import GeoService, bearing_delta_degrees
from app.services.matching_policy import (
    ACTIVE_MATCH_STATUSES,
    AUTO_REACTIVATE_CLOSE_REASON_MARKERS,
    DESTINATION_ACCEPTABLE_KM,
    DESTINATION_NEAR_KM,
    DETOUR_ACCEPTABLE_KM,
    DETOUR_MAX_RATIO,
    DETOUR_NEAR_KM,
    MIN_RECOMMEND_SCORE,
    PICKUP_ACCEPTABLE_KM,
    PICKUP_NEAR_KM,
    REEVALUATE_MATCH_STATUSES,
    ROUTE_PASS_ACCEPTABLE_KM,
    ROUTE_PASS_NEAR_KM,
    TIME_ACCEPTABLE_EARLY_HOURS,
    TIME_ACCEPTABLE_LATE_HOURS,
    TIME_EXACT_WINDOW_HOURS,
    TIME_FLEXIBLE_WINDOW_HOURS,
    normalize_truck_type,
    truck_type_match,
    truck_type_tags,
)
from app.services.session_completion import session_completion


class MatchingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.geo = GeoService(db)

    def match_all(self) -> dict[str, int]:
        created = 0
        updated = 0
        skipped = self._close_duplicate_confirmed_matches()
        reevaluate_cargo_ids = self._reevaluate_cargo_ids_query()
        cargos = self.db.scalars(
            select(Cargo).where(
                or_(
                    Cargo.status.in_(["pending_match", "collecting"]),
                    (Cargo.status == "matched") & Cargo.id.in_(reevaluate_cargo_ids),
                )
            )
        ).all()
        for cargo in cargos:
            result = self.match_cargo(cargo.id, commit=False)
            created += result["created"]
            updated += result["updated"]
            skipped += result.get("skipped", 0)
        self.db.commit()
        return {"created": created, "updated": updated, "skipped": skipped}

    def match_cargo(self, cargo_id: int, *, commit: bool = True) -> dict[str, int]:
        cargo = self.db.get(Cargo, cargo_id)
        if cargo is None:
            return {"created": 0, "updated": 0, "skipped": 0}

        self.db.flush()
        skipped = self._close_confirmed_transport_conflicts(cargo_id=cargo.id)
        if confirmed_match := self._confirmed_match_for_cargo(cargo.id):
            self._sync_confirmed_match_resources(confirmed_match)
            if commit:
                self.db.commit()
            return {"created": 0, "updated": 0, "skipped": skipped}

        vehicles = self.db.scalars(
            select(Vehicle).where(Vehicle.status == "available")
        ).all()
        created = 0
        updated = 0
        skipped += self._close_unavailable_vehicle_records_for_cargo(cargo)
        best_score = 0
        for vehicle in vehicles:
            score, reason, details = self._score(cargo, vehicle)
            if self._should_skip_recommendation(details):
                if self._close_unfit_record(cargo.id, vehicle.id, details):
                    skipped += 1
                elif self._get_record(cargo.id, vehicle.id) is None:
                    skipped += 1
                continue
            if score < MIN_RECOMMEND_SCORE:
                if self._close_below_threshold_record(cargo.id, vehicle.id, details):
                    skipped += 1
                continue
            best_score = max(best_score, score)
            record = self._get_record(cargo.id, vehicle.id)
            if record:
                if record.status in REEVALUATE_MATCH_STATUSES:
                    self._refresh_recommended_record(record, score, reason, details)
                    updated += 1
                    continue
                if self._reactivate_closed_record(record, score, reason, details):
                    updated += 1
                continue
            else:
                self.db.add(
                    MatchRecord(
                        cargo_id=cargo.id,
                        vehicle_id=vehicle.id,  # 改为 vehicle_id
                        score=Decimal(str(score)),
                        status="recommended",
                        reason=reason,
                        details=details,
                    )
                )
                created += 1

        if best_score >= MIN_RECOMMEND_SCORE and cargo.status == "pending_match":
            cargo.status = "matched"
        self._reopen_cargo_if_without_active_match(cargo)

        if commit:
            self.db.commit()
        return {"created": created, "updated": updated, "skipped": skipped}

    def match_vehicle(self, vehicle_id: int, *, commit: bool = True) -> dict[str, int]:
        """为车辆找所有待匹配的货源"""
        vehicle = self.db.get(Vehicle, vehicle_id)
        if vehicle is None:
            return {"created": 0, "updated": 0, "skipped": 0}
        self.db.flush()
        skipped = self._close_confirmed_transport_conflicts(vehicle_id=vehicle.id)
        if confirmed_match := self._confirmed_match_for_vehicle(vehicle.id):
            self._sync_confirmed_match_resources(confirmed_match)
            if commit:
                self.db.commit()
            return {"created": 0, "updated": 0, "skipped": skipped}
        if vehicle.status != "available":
            skipped += self._close_unavailable_vehicle_records(vehicle)
            if commit:
                self.db.commit()
            return {"created": 0, "updated": 0, "skipped": skipped}
        reevaluate_cargo_ids = self._reevaluate_cargo_ids_query()
        cargos = self.db.scalars(
            select(Cargo).where(
                or_(
                    Cargo.status.in_(["pending_match", "collecting"]),
                    (Cargo.status == "matched") & Cargo.id.in_(reevaluate_cargo_ids),
                )
            )
        ).all()
        created = 0
        updated = 0
        for cargo in cargos:
            score, reason, details = self._score(cargo, vehicle)
            if self._should_skip_recommendation(details):
                if self._close_unfit_record(cargo.id, vehicle.id, details):
                    skipped += 1
                elif self._get_record(cargo.id, vehicle.id) is None:
                    skipped += 1
                self._reopen_cargo_if_without_active_match(cargo)
                continue
            if score < MIN_RECOMMEND_SCORE:
                if self._close_below_threshold_record(cargo.id, vehicle.id, details):
                    skipped += 1
                    self._reopen_cargo_if_without_active_match(cargo)
                continue
            record = self._get_record(cargo.id, vehicle.id)
            if record:
                if record.status in REEVALUATE_MATCH_STATUSES:
                    self._refresh_recommended_record(record, score, reason, details)
                    updated += 1
                elif self._reactivate_closed_record(record, score, reason, details):
                    updated += 1
            else:
                self.db.add(
                    MatchRecord(
                        cargo_id=cargo.id,
                        vehicle_id=vehicle.id,
                        score=Decimal(str(score)),
                        status="recommended",
                        reason=reason,
                        details=details,
                    )
                )
                created += 1
            if cargo.status == "pending_match":
                cargo.status = "matched"
            self._reopen_cargo_if_without_active_match(cargo)
        if commit:
            self.db.commit()
        return {"created": created, "updated": updated, "skipped": skipped}

    def _get_record(self, cargo_id: int, vehicle_id: int) -> MatchRecord | None:
        return self.db.scalar(
            select(MatchRecord)
            .where(
                MatchRecord.cargo_id == cargo_id,
                MatchRecord.vehicle_id == vehicle_id,
            )
            .order_by(
                case(
                    (MatchRecord.status == "recommended", 0),
                    (MatchRecord.status == "confirmed", 2),
                    else_=3,
                ),
                MatchRecord.updated_at.desc(),
                MatchRecord.id.desc(),
            )
            .limit(1)
        )

    def _matched_cargo_needs_reevaluation(self, cargo_id: int) -> bool:
        vehicle_ids = self.db.scalars(
            select(MatchRecord.vehicle_id)
            .where(MatchRecord.cargo_id == cargo_id)
            .distinct()
        ).all()
        for vehicle_id in vehicle_ids:
            record = self._get_record(cargo_id, vehicle_id)
            if record is None:
                continue
            if record.status in REEVALUATE_MATCH_STATUSES:
                return True
            if self._closed_record_can_auto_reactivate(record):
                return True
        return False

    @classmethod
    def _reevaluate_cargo_ids_query(cls):
        return select(MatchRecord.cargo_id).where(
            or_(
                MatchRecord.status.in_(REEVALUATE_MATCH_STATUSES),
                cls._auto_reactivatable_closed_record_filter(),
            )
        )

    @staticmethod
    def _auto_reactivatable_closed_record_filter():
        close_reason_matches = or_(
            *[
                MatchRecord.close_reason.contains(marker)
                for marker in AUTO_REACTIVATE_CLOSE_REASON_MARKERS
            ]
        )
        reason_matches = or_(
            *[
                MatchRecord.reason.contains(marker)
                for marker in AUTO_REACTIVATE_CLOSE_REASON_MARKERS
            ]
        )
        close_reason_missing = or_(MatchRecord.close_reason.is_(None), MatchRecord.close_reason == "")
        return and_(
            MatchRecord.status == "superseded",
            or_(MatchRecord.closed_by.is_(None), MatchRecord.closed_by == "system"),
            or_(close_reason_matches, and_(close_reason_missing, reason_matches)),
        )

    def _confirmed_match_for_cargo(self, cargo_id: int) -> MatchRecord | None:
        return self.db.scalar(
            select(MatchRecord)
            .where(
                MatchRecord.cargo_id == cargo_id,
                MatchRecord.status == "confirmed",
            )
            .order_by(*self._confirmed_match_order())
            .limit(1)
        )

    def _confirmed_match_for_vehicle(self, vehicle_id: int) -> MatchRecord | None:
        return self.db.scalar(
            select(MatchRecord)
            .where(
                MatchRecord.vehicle_id == vehicle_id,
                MatchRecord.status == "confirmed",
            )
            .order_by(*self._confirmed_match_order())
            .limit(1)
        )

    @staticmethod
    def _confirmed_match_order():
        return (
            MatchRecord.confirmed_at.desc(),
            MatchRecord.updated_at.desc(),
            MatchRecord.id.desc(),
        )

    def close_confirmed_transport_conflicts(
        self,
        *,
        cargo_id: int | None = None,
        vehicle_id: int | None = None,
        preferred_match: MatchRecord | None = None,
    ) -> int:
        self.db.flush()
        return self._close_confirmed_transport_conflicts(
            cargo_id=cargo_id,
            vehicle_id=vehicle_id,
            preferred_match=preferred_match,
        )

    def close_duplicate_confirmed_matches(
        self,
        *,
        cargo_id: int | None = None,
        vehicle_id: int | None = None,
        preferred_match: MatchRecord | None = None,
    ) -> int:
        self.db.flush()
        return self._close_duplicate_confirmed_matches(
            cargo_id=cargo_id,
            vehicle_id=vehicle_id,
            preferred_match=preferred_match,
        )

    def _close_confirmed_transport_conflicts(
        self,
        *,
        cargo_id: int | None = None,
        vehicle_id: int | None = None,
        preferred_match: MatchRecord | None = None,
    ) -> int:
        closed = self._close_duplicate_confirmed_matches(
            cargo_id=cargo_id,
            vehicle_id=vehicle_id,
            preferred_match=preferred_match,
        )
        conditions = []
        if cargo_id is not None:
            conditions.append(MatchRecord.cargo_id == cargo_id)
            if confirmed_match := self._confirmed_match_for_cargo(cargo_id):
                self._sync_confirmed_match_resources(confirmed_match)
        if vehicle_id is not None:
            conditions.append(MatchRecord.vehicle_id == vehicle_id)
            if confirmed_match := self._confirmed_match_for_vehicle(vehicle_id):
                self._sync_confirmed_match_resources(confirmed_match)
        if not conditions:
            return closed
        conflicts = self.db.scalars(
            select(MatchRecord).where(
                MatchRecord.status.in_(REEVALUATE_MATCH_STATUSES),
                or_(*conditions),
            )
        ).all()
        for record in conflicts:
            confirmed_match = self._confirmed_match_for_cargo(
                record.cargo_id
            ) or self._confirmed_match_for_vehicle(record.vehicle_id)
            if confirmed_match is None:
                continue
            self._sync_confirmed_match_resources(confirmed_match)
            mark_match_superseded(record, f"已由匹配#{confirmed_match.id}确认")
            closed += 1
        return closed

    def _close_duplicate_confirmed_matches(
        self,
        *,
        cargo_id: int | None = None,
        vehicle_id: int | None = None,
        preferred_match: MatchRecord | None = None,
    ) -> int:
        if preferred_match is not None and preferred_match.status == "confirmed":
            if preferred_match.confirmed_at is None:
                preferred_match.confirmed_at = datetime.now(UTC).replace(tzinfo=None)
            self._sync_confirmed_match_resources(preferred_match)
        matches = self._confirmed_matches_for_conflict_scope(
            cargo_id=cargo_id,
            vehicle_id=vehicle_id,
            preferred_match=preferred_match,
        )
        if len(matches) < 2:
            for match in matches:
                self._sync_confirmed_match_resources(match)
            return 0

        kept_by_cargo: dict[int, MatchRecord] = {}
        kept_by_vehicle: dict[int, MatchRecord] = {}
        duplicates: list[tuple[MatchRecord, MatchRecord]] = []
        for match in matches:
            if match.status != "confirmed":
                continue
            canonical = kept_by_cargo.get(match.cargo_id) or kept_by_vehicle.get(
                match.vehicle_id
            )
            if canonical:
                duplicates.append((match, canonical))
                continue
            kept_by_cargo[match.cargo_id] = match
            kept_by_vehicle[match.vehicle_id] = match

        closed = 0
        for duplicate, canonical in duplicates:
            if duplicate.status != "confirmed":
                continue
            self._sync_confirmed_match_resources(canonical)
            mark_match_superseded(duplicate, f"已由匹配#{canonical.id}确认")
            self.db.flush()
            self._release_duplicate_confirmed_resources(duplicate, canonical)
            closed += 1

        synced: set[int] = set()
        for canonical in [*kept_by_cargo.values(), *kept_by_vehicle.values()]:
            if canonical.id in synced or canonical.status != "confirmed":
                continue
            self._sync_confirmed_match_resources(canonical)
            synced.add(canonical.id)
        return closed

    def _confirmed_matches_for_conflict_scope(
        self,
        *,
        cargo_id: int | None = None,
        vehicle_id: int | None = None,
        preferred_match: MatchRecord | None = None,
    ) -> list[MatchRecord]:
        conditions = []
        if cargo_id is not None:
            conditions.append(MatchRecord.cargo_id == cargo_id)
        if vehicle_id is not None:
            conditions.append(MatchRecord.vehicle_id == vehicle_id)
        if preferred_match is not None and preferred_match.status == "confirmed":
            conditions.extend(
                [
                    MatchRecord.cargo_id == preferred_match.cargo_id,
                    MatchRecord.vehicle_id == preferred_match.vehicle_id,
                ]
            )
        stmt = select(MatchRecord).where(MatchRecord.status == "confirmed")
        if conditions:
            stmt = stmt.where(or_(*conditions))
        matches = self.db.scalars(stmt.order_by(*self._confirmed_match_order())).all()
        if preferred_match is None or preferred_match.status != "confirmed":
            return matches
        return [preferred_match, *[match for match in matches if match.id != preferred_match.id]]

    def _release_duplicate_confirmed_resources(
        self, duplicate: MatchRecord, canonical: MatchRecord
    ) -> None:
        if duplicate.cargo_id != canonical.cargo_id:
            cargo = duplicate.cargo or self.db.get(Cargo, duplicate.cargo_id)
            if (
                cargo
                and cargo.status == "matched"
                and not self._cargo_has_active_match(cargo.id)
            ):
                cargo.status = "pending_match"
        if duplicate.vehicle_id != canonical.vehicle_id:
            vehicle = duplicate.vehicle or self.db.get(Vehicle, duplicate.vehicle_id)
            if (
                vehicle
                and vehicle.status == "on_trip"
                and not self._vehicle_has_confirmed_match(vehicle.id)
            ):
                vehicle.status = "available"

    def _sync_confirmed_match_resources(self, match: MatchRecord) -> None:
        cargo = match.cargo or self.db.get(Cargo, match.cargo_id)
        vehicle = match.vehicle or self.db.get(Vehicle, match.vehicle_id)
        if cargo and cargo.status not in {"completed", "cancelled"}:
            cargo.status = "matched"
        if vehicle:
            vehicle.status = "on_trip"

    @staticmethod
    def _merge_match_details(
        existing: dict[str, Any] | None, scoring_details: dict[str, Any]
    ) -> dict[str, Any]:
        merged = dict(scoring_details)
        for key in (
            "notices",
            "confirmations",
            "rejections",
            "cancellations",
            "completions",
            "reassignments",
            "deduped_match_ids",
        ):
            if existing and key in existing:
                merged[key] = existing[key]
        return merged

    def _refresh_recommended_record(
        self,
        record: MatchRecord,
        score: int,
        reason: str,
        details: dict[str, Any],
    ) -> None:
        record.score = Decimal(str(score))
        record.reason = reason
        record.details = self._merge_match_details(record.details, details)

    def _reactivate_closed_record(
        self,
        record: MatchRecord,
        score: int,
        reason: str,
        details: dict[str, Any],
    ) -> bool:
        if not self._closed_record_can_auto_reactivate(record):
            return False
        self._refresh_recommended_record(record, score, reason, details)
        record.status = "recommended"
        record.closed_at = None
        record.closed_by = None
        record.close_reason = None
        record.recommended_at = datetime.now(UTC).replace(tzinfo=None)
        return True

    @staticmethod
    def _closed_record_can_auto_reactivate(record: MatchRecord) -> bool:
        if record.status != "superseded" or record.closed_by not in {None, "system"}:
            return False
        close_reason = str(record.close_reason or "")
        close_text = close_reason or str(record.reason or "")
        return any(marker in close_text for marker in AUTO_REACTIVATE_CLOSE_REASON_MARKERS)

    def _close_unfit_record(
        self, cargo_id: int, vehicle_id: int, details: dict[str, Any]
    ) -> bool:
        record = self._get_record(cargo_id, vehicle_id)
        if record is None or record.status not in REEVALUATE_MATCH_STATUSES:
            return False
        gates = details.get("recommendation_gates") or {}
        reasons = gates.get("hard_block_reasons") or ["关键条件不满足"]
        self._supersede_record(record, details, f"推荐拦截：{'、'.join(reasons)}")
        return True

    def _close_below_threshold_record(
        self, cargo_id: int, vehicle_id: int, details: dict[str, Any]
    ) -> bool:
        record = self._get_record(cargo_id, vehicle_id)
        if record is None or record.status not in REEVALUATE_MATCH_STATUSES:
            return False
        score = int(details.get("score") or 0)
        self._supersede_record(
            record,
            details,
            f"推荐失效：分数{score}低于阈值{MIN_RECOMMEND_SCORE}",
        )
        return True

    def _close_unavailable_vehicle_records_for_cargo(self, cargo: Cargo) -> int:
        records = self.db.scalars(
            select(MatchRecord).where(
                MatchRecord.cargo_id == cargo.id,
                MatchRecord.status.in_(REEVALUATE_MATCH_STATUSES),
            )
        ).all()
        closed = 0
        for record in records:
            vehicle = record.vehicle or self.db.get(Vehicle, record.vehicle_id)
            if vehicle and vehicle.status == "available":
                continue
            if self._close_unavailable_vehicle_record(record, vehicle):
                closed += 1
        if closed:
            self._reopen_cargo_if_without_active_match(cargo)
        return closed

    def _close_unavailable_vehicle_records(self, vehicle: Vehicle) -> int:
        records = self.db.scalars(
            select(MatchRecord).where(
                MatchRecord.vehicle_id == vehicle.id,
                MatchRecord.status.in_(REEVALUATE_MATCH_STATUSES),
            )
        ).all()
        closed = 0
        touched_cargo: dict[int, Cargo] = {}
        for record in records:
            if self._close_unavailable_vehicle_record(record, vehicle):
                closed += 1
                cargo = record.cargo or self.db.get(Cargo, record.cargo_id)
                if cargo:
                    touched_cargo[cargo.id] = cargo
        for cargo in touched_cargo.values():
            self._reopen_cargo_if_without_active_match(cargo)
        return closed

    def _close_unavailable_vehicle_record(
        self, record: MatchRecord, vehicle: Vehicle | None
    ) -> bool:
        if record.status not in REEVALUATE_MATCH_STATUSES:
            return False
        vehicle_status = vehicle.status if vehicle else "missing"
        details = self._unavailable_vehicle_details(vehicle_status)
        self._supersede_record(record, details, f"推荐拦截：车辆不可用({vehicle_status})")
        return True

    @staticmethod
    def _unavailable_vehicle_details(vehicle_status: str) -> dict[str, Any]:
        return {
            "driver_status": vehicle_status,
            "recommendation_gates": {
                "hard_block": True,
                "hard_block_reasons": ["车辆不可用"],
                "quality": "blocked",
            },
        }

    def _supersede_record(
        self, record: MatchRecord, details: dict[str, Any], close_reason: str
    ) -> None:
        mark_match_superseded(record, close_reason)
        record.details = self._merge_match_details(record.details, details)

    def _reopen_cargo_if_without_active_match(self, cargo: Cargo) -> None:
        if cargo.status != "matched":
            return
        self.db.flush()
        if not self._cargo_has_active_match(cargo.id):
            if self._cargo_has_admin_closed_match(cargo.id) and self._cargo_has_auto_reactivatable_closed_match(cargo.id):
                return
            cargo.status = "pending_match"

    def _cargo_has_active_match(self, cargo_id: int) -> bool:
        return bool(
            self.db.scalar(
                select(MatchRecord.id)
                .where(
                    MatchRecord.cargo_id == cargo_id,
                    MatchRecord.status.in_(ACTIVE_MATCH_STATUSES),
                )
                .limit(1)
            )
        )

    def _cargo_has_admin_closed_match(self, cargo_id: int) -> bool:
        return bool(
            self.db.scalar(
                select(MatchRecord.id)
                .where(
                    MatchRecord.cargo_id == cargo_id,
                    MatchRecord.status == "superseded",
                    MatchRecord.closed_by == "admin",
                )
                .limit(1)
            )
        )

    def _cargo_has_auto_reactivatable_closed_match(self, cargo_id: int) -> bool:
        return bool(
            self.db.scalar(
                select(MatchRecord.id)
                .where(
                    MatchRecord.cargo_id == cargo_id,
                    self._auto_reactivatable_closed_record_filter(),
                )
                .limit(1)
            )
        )

    def _vehicle_has_confirmed_match(self, vehicle_id: int) -> bool:
        return bool(
            self.db.scalar(
                select(MatchRecord.id)
                .where(
                    MatchRecord.vehicle_id == vehicle_id,
                    MatchRecord.status == "confirmed",
                )
                .limit(1)
            )
        )

    @staticmethod
    def _should_skip_recommendation(details: dict[str, Any]) -> bool:
        gates = details.get("recommendation_gates") or {}
        return bool(gates.get("hard_block"))

    def _score(self, cargo: Cargo, vehicle: Vehicle) -> tuple[int, str, dict[str, Any]]:
        score = 0
        reasons: list[str] = []
        driver = vehicle.driver  # 获取司机信息
        cargo_origin = self._best_location(cargo.from_address, cargo.from_city)
        cargo_destination = self._best_location(cargo.to_address, cargo.to_city)
        vehicle_origin = self._best_location(vehicle.current_address, vehicle.current_city)
        vehicle_destination = self._best_location(vehicle.target_address, vehicle.target_city)
        details: dict[str, Any] = {
            "pickup": {
                "cargo_location": cargo_origin,
                "vehicle_location": vehicle_origin,
                "driver_location": vehicle_origin,
                "distance_km": None,
                "straight_distance_km": None,
                "distance_source": None,
                "verdict": "missing",
            },
            "destination": {
                "cargo_location": cargo_destination,
                "vehicle_location": vehicle_destination,
                "driver_location": vehicle_destination,
                "distance_km": None,
                "straight_distance_km": None,
                "distance_source": None,
                "verdict": "missing",
                "route_off_km": None,
                "route_position_ratio": None,
            },
            "truck": {
                "required_type": cargo.truck_type_required,
                "vehicle_type": vehicle.truck_type,
                "required_length": cargo.truck_length_required,
                "vehicle_length": vehicle.truck_length,
                "verdict": "missing",
            },
            "capacity": {
                "cargo_weight_ton": float(cargo.weight_ton) if cargo.weight_ton else None,
                "vehicle_capacity_ton": float(vehicle.capacity_ton) if vehicle.capacity_ton else None,
                "verdict": "missing",
            },
            "time": {
                "cargo_load_time": self._datetime_payload(cargo.load_time),
                "vehicle_available_time": self._datetime_payload(vehicle.available_time),
                "delta_hours": None,
                "verdict": "missing",
            },
            "customer_risk": {
                "cargo_owner_credit": None,
                "driver_credit": None,
                "same_customer": False,
                "cargo_owner_tags": [],
                "driver_tags": [],
                "verdict": "missing",
            },
            "route_alignment": {
                "cargo_route_km": None,
                "driver_route_km": None,
                "bearing_delta_degree": None,
                "verdict": "missing",
            },
            "detour": {
                "direct_driver_route_km": None,
                "with_cargo_route_km": None,
                "detour_km": None,
                "detour_ratio": None,
                "verdict": "missing",
            },
            "strategy": {
                "min_recommend_score": MIN_RECOMMEND_SCORE,
                "pickup_near_km": PICKUP_NEAR_KM,
                "pickup_acceptable_km": PICKUP_ACCEPTABLE_KM,
                "destination_near_km": DESTINATION_NEAR_KM,
                "destination_acceptable_km": DESTINATION_ACCEPTABLE_KM,
                "route_pass_near_km": ROUTE_PASS_NEAR_KM,
                "route_pass_acceptable_km": ROUTE_PASS_ACCEPTABLE_KM,
                "detour_near_km": DETOUR_NEAR_KM,
                "detour_acceptable_km": DETOUR_ACCEPTABLE_KM,
                "detour_max_ratio": DETOUR_MAX_RATIO,
                "time_acceptable_early_hours": TIME_ACCEPTABLE_EARLY_HOURS,
                "geo_provider": "amap_driving_or_cached_estimate",
            },
            "recommendation_gates": {
                "hard_block": False,
                "hard_block_reasons": [],
                "quality": "candidate",
            },
        }
        details["business_completeness"] = self._business_completeness(cargo, vehicle)

        if vehicle.status == "available":
            score += 8
            reasons.append("车辆可用")
            details["driver_status"] = "available"
        else:
            details["driver_status"] = vehicle.status

        pickup_route = self.geo.route_metrics(vehicle_origin, cargo_origin)
        pickup_distance = pickup_route["distance_km"] if pickup_route else None
        if pickup_route:
            details["pickup"].update(
                {
                    "distance_km": self._rounded_distance(pickup_distance),
                    "straight_distance_km": self._rounded_distance(
                        pickup_route.get("straight_distance_km")
                    ),
                    "distance_source": pickup_route.get("distance_source"),
                    "cargo_coordinate": self._coordinate_payload(
                        pickup_route, "destination"
                    ),
                    "driver_coordinate": self._coordinate_payload(pickup_route, "origin"),
                    "cargo_coordinate_source": pickup_route.get("destination_source"),
                    "driver_coordinate_source": pickup_route.get("origin_source"),
                    "duration_minutes": self._rounded_duration(
                        pickup_route.get("duration_minutes")
                    ),
                }
            )
        if cargo_origin and vehicle_origin:
            if self._city_match(cargo_origin, vehicle_origin):
                score += 30
                reasons.append("装货地匹配")
                details["pickup"]["verdict"] = "exact"
            elif pickup_distance is not None and pickup_distance <= PICKUP_NEAR_KM:
                score += 24
                reasons.append(f"装货地附近{pickup_distance:.0f}km")
                details["pickup"]["verdict"] = "near"
            elif pickup_distance is not None and pickup_distance <= PICKUP_ACCEPTABLE_KM:
                score += 14
                reasons.append(f"装货地可调{pickup_distance:.0f}km")
                details["pickup"]["verdict"] = "acceptable"
            elif pickup_distance is not None:
                score -= 8
                reasons.append(f"装货地较远{pickup_distance:.0f}km")
                details["pickup"]["verdict"] = "far"
            else:
                reasons.append("装货地需确认")
                details["pickup"]["verdict"] = "unresolved"

        destination_route = self.geo.route_metrics(cargo_destination, vehicle_destination)
        destination_distance = destination_route["distance_km"] if destination_route else None
        if destination_route:
            details["destination"].update(
                {
                    "distance_km": self._rounded_distance(destination_distance),
                    "straight_distance_km": self._rounded_distance(
                        destination_route.get("straight_distance_km")
                    ),
                    "distance_source": destination_route.get("distance_source"),
                    "cargo_coordinate": self._coordinate_payload(
                        destination_route, "origin"
                    ),
                    "driver_coordinate": self._coordinate_payload(
                        destination_route, "destination"
                    ),
                    "cargo_coordinate_source": destination_route.get("origin_source"),
                    "driver_coordinate_source": destination_route.get(
                        "destination_source"
                    ),
                    "duration_minutes": self._rounded_duration(
                        destination_route.get("duration_minutes")
                    ),
                }
            )
        route_pass = self.geo.route_segment_metrics(
            vehicle_origin, vehicle_destination, cargo_destination
        )
        if route_pass:
            details["destination"]["route_off_km"] = self._rounded_distance(
                route_pass["off_route_km"]
            )
            details["destination"]["route_position_ratio"] = round(
                route_pass["position_ratio"], 2
            )

        if cargo_destination and vehicle_destination:
            if self._city_match(cargo_destination, vehicle_destination):
                score += 38
                reasons.append("目的地匹配")
                details["destination"]["verdict"] = "exact"
            elif destination_distance is not None and destination_distance <= DESTINATION_NEAR_KM:
                score += 30
                reasons.append(f"目的地附近{destination_distance:.0f}km")
                details["destination"]["verdict"] = "near"
            elif self._route_passes_destination(route_pass, ROUTE_PASS_NEAR_KM):
                score += 26
                reasons.append(f"顺路经过卸货地附近{route_pass['off_route_km']:.0f}km")
                details["destination"]["verdict"] = "route_near"
            elif self._route_passes_destination(route_pass, ROUTE_PASS_ACCEPTABLE_KM):
                score += 18
                reasons.append(f"顺路可带{route_pass['off_route_km']:.0f}km")
                details["destination"]["verdict"] = "route_acceptable"
            elif (
                destination_distance is not None
                and destination_distance <= DESTINATION_ACCEPTABLE_KM
            ):
                score += 18
                reasons.append(f"方向相近{destination_distance:.0f}km")
                details["destination"]["verdict"] = "similar_direction"
            elif destination_distance is not None:
                score -= 18
                reasons.append(f"目的地不匹配{destination_distance:.0f}km")
                details["destination"]["verdict"] = "far"
            else:
                score += 8
                reasons.append("方向待确认")
                details["destination"]["verdict"] = "unresolved"

        if cargo_destination and not vehicle_destination:
            score += 6
            reasons.append("目的地待确认")
            details["destination"]["verdict"] = "driver_missing"

        if vehicle_destination and not cargo_destination:
            score += 6
            reasons.append("货源目的地待补充")
            details["destination"]["verdict"] = "cargo_missing"

        if cargo.truck_type_required and vehicle.truck_type:
            type_match, required_tags, vehicle_tags = self._truck_type_match(
                cargo.truck_type_required, vehicle.truck_type
            )
            details["truck"]["required_type_tags"] = sorted(required_tags)
            details["truck"]["vehicle_type_tags"] = sorted(vehicle_tags)
            if type_match is True:
                details["truck"]["type_match"] = True
                score += 18
                reasons.append("车型匹配")
            elif type_match is False:
                details["truck"]["type_match"] = False
                score -= 12

        cargo_length = self._length_value(cargo.truck_length_required)
        vehicle_length = self._length_value(vehicle.truck_length)
        details["truck"]["required_length_value"] = cargo_length
        details["truck"]["driver_length_value"] = vehicle_length
        if cargo_length and vehicle_length:
            if vehicle_length < cargo_length:
                score -= 15
                details["truck"]["length_match"] = False
                details["truck"]["length_verdict"] = "insufficient"
            elif self._small_truck_length_overqualified(cargo_length, vehicle_length):
                score -= 15
                reasons.append("车长过长")
                details["truck"]["length_match"] = False
                details["truck"]["length_verdict"] = "oversized"
            else:
                score += 12
                reasons.append("车长满足")
                details["truck"]["length_match"] = True
                details["truck"]["length_verdict"] = "match"

        if "type_match" in details["truck"] or "length_match" in details["truck"]:
            type_match = details["truck"].get("type_match")
            length_match = details["truck"].get("length_match")
            if False in {type_match, length_match}:
                details["truck"]["verdict"] = "mismatch"
            elif True in {type_match, length_match}:
                details["truck"]["verdict"] = "match"

        if cargo.weight_ton and vehicle.capacity_ton:
            if float(vehicle.capacity_ton) >= float(cargo.weight_ton):
                score += 10
                reasons.append("载重满足")
                details["capacity"]["verdict"] = "match"
            else:
                score -= 20
                details["capacity"]["verdict"] = "insufficient"

        time_score, time_reason = self._score_time_window(cargo, vehicle, details)
        score += time_score
        if time_reason:
            reasons.append(time_reason)

        customer_score, customer_reason = self._score_customer_risk(cargo, vehicle, details)
        score += customer_score
        if customer_reason:
            reasons.append(customer_reason)

        route_score, route_reason = self._score_route_alignment(cargo, vehicle, details)
        score += route_score
        if route_reason:
            reasons.append(route_reason)

        detour_score, detour_reason = self._score_detour_cost(cargo, vehicle, details)
        score += detour_score
        if detour_reason:
            reasons.append(detour_reason)

        if not reasons:
            reasons.append("信息不足，需人工确认")
        final_score = max(0, min(score, 100))
        self._apply_recommendation_gates(details, final_score)
        details["score"] = final_score
        details["reasons"] = reasons
        return final_score, "；".join(reasons), details

    @staticmethod
    def _apply_recommendation_gates(details: dict[str, Any], score: int) -> None:
        gates = details["recommendation_gates"]
        hard_reasons: list[str] = []
        truck = details.get("truck") or {}
        capacity = details.get("capacity") or {}
        destination = details.get("destination") or {}
        pickup = details.get("pickup") or {}
        detour = details.get("detour") or {}
        time = details.get("time") or {}
        if (
            destination.get("verdict") == "far"
            and pickup.get("verdict") in {"exact", "near", "acceptable"}
            and detour.get("verdict") not in {"low", "acceptable"}
        ):
            hard_reasons.append("目的地不匹配")
        if (
            destination.get("verdict") == "similar_direction"
            and detour.get("verdict") in {"medium", "high"}
        ):
            hard_reasons.append("绕行偏高")
        if truck.get("type_match") is False:
            hard_reasons.append("车型不匹配")
        if truck.get("length_match") is False:
            if truck.get("length_verdict") == "oversized":
                hard_reasons.append("车长过长")
            else:
                hard_reasons.append("车长不足")
        if capacity.get("verdict") == "insufficient":
            hard_reasons.append("载重不足")
        if (
            time.get("verdict") == "conflict"
            and float(time.get("delta_hours") or 0) >= TIME_ACCEPTABLE_EARLY_HOURS
        ):
            hard_reasons.append("时间冲突")
        customer_risk = details.get("customer_risk") or {}
        if customer_risk.get("same_customer"):
            hard_reasons.append("货主和司机为同一客户")
        gates["hard_block_reasons"] = hard_reasons
        gates["hard_block"] = bool(hard_reasons)
        if gates["hard_block"]:
            gates["quality"] = "blocked"
        elif score >= 80:
            gates["quality"] = "strong"
        elif score >= 65:
            gates["quality"] = "good"
        elif score >= MIN_RECOMMEND_SCORE:
            gates["quality"] = "candidate"
        else:
            gates["quality"] = "weak"

    def _score_time_window(
        self, cargo: Cargo, vehicle: Vehicle, details: dict[str, Any]
    ) -> tuple[int, str | None]:
        time_details = details["time"]
        if not cargo.load_time and not vehicle.available_time:
            time_details["verdict"] = "missing"
            return 0, None
        if cargo.load_time and not vehicle.available_time:
            time_details["verdict"] = "driver_missing"
            return 0, "司机可装时间待确认"
        if vehicle.available_time and not cargo.load_time:
            time_details["verdict"] = "cargo_missing"
            return 0, "装货时间待补充"

        assert cargo.load_time is not None
        assert vehicle.available_time is not None
        delta_hours = (vehicle.available_time - cargo.load_time).total_seconds() / 3600
        time_details["delta_hours"] = round(delta_hours, 2)

        if abs(delta_hours) <= TIME_EXACT_WINDOW_HOURS:
            time_details["verdict"] = "match"
            if delta_hours <= 0:
                return 10, "时间匹配"
            return 8, f"司机可装时间晚{delta_hours:.1f}小时，可协调"
        if delta_hours < 0:
            early_hours = abs(delta_hours)
            if early_hours <= TIME_ACCEPTABLE_EARLY_HOURS:
                time_details["verdict"] = "early"
                return 2, f"司机可装时间早{early_hours:.1f}小时，需确认能否等待"
            time_details["verdict"] = "too_early"
            return -12, f"司机可装时间早{early_hours:.1f}小时，需重新确认档期"
        if delta_hours <= TIME_FLEXIBLE_WINDOW_HOURS:
            time_details["verdict"] = "flexible"
            return 4, f"司机可装时间晚{delta_hours:.1f}小时，需协调"
        if delta_hours <= TIME_ACCEPTABLE_LATE_HOURS:
            time_details["verdict"] = "late"
            return -10, f"司机可装时间晚{delta_hours:.1f}小时"

        time_details["verdict"] = "conflict"
        return -28, f"时间冲突，司机晚{delta_hours:.1f}小时"

    def _score_customer_risk(
        self, cargo: Cargo, vehicle: Vehicle, details: dict[str, Any]
    ) -> tuple[int, str | None]:
        cargo_customer = self.db.get(Customer, cargo.customer_id) if cargo.customer_id else None
        vehicle_customer = vehicle.driver.customer if vehicle.driver else None
        if (
            cargo_customer
            and vehicle_customer
            and cargo_customer.id == vehicle_customer.id
        ):
            details["customer_risk"]["same_customer"] = True
        profiles = [
            ("cargo_owner", cargo_customer, "货主"),
            ("driver", vehicle_customer, "司机"),
        ]
        score = 0
        risk_labels: list[str] = []
        trusted_labels: list[str] = []

        for key, customer, label in profiles:
            credit = customer.credit_level if customer else None
            tags = customer.tags or [] if customer else []
            details["customer_risk"][f"{key}_credit"] = credit
            details["customer_risk"][f"{key}_tags"] = tags[:5]

            normalized_credit = str(credit or "").strip().lower()
            normalized_tags = {str(tag).strip().lower() for tag in tags}
            is_risk = normalized_credit in {"risk", "c", "黑名单", "风险"} or bool(
                normalized_tags & {"风险", "黑名单", "欠款", "投诉"}
            )
            if is_risk:
                score -= 18
                risk_labels.append(label)
                continue
            if normalized_credit == "a":
                score += 4
                trusted_labels.append(f"{label}A级")
            elif normalized_credit == "b":
                score += 2
                trusted_labels.append(f"{label}B级")
            elif normalized_credit:
                score -= 4

        if risk_labels:
            details["customer_risk"]["verdict"] = "risk"
            return score, f"{'、'.join(risk_labels)}风险需人工复核"
        if details["customer_risk"].get("same_customer"):
            details["customer_risk"]["verdict"] = "same_customer"
            return score, "货主和司机为同一客户，需人工拆分身份后再匹配"
        if trusted_labels:
            details["customer_risk"]["verdict"] = "trusted"
            return score, "客户信用较好"
        details["customer_risk"]["verdict"] = "neutral"
        return score, None

    def _score_route_alignment(
        self, cargo: Cargo, vehicle: Vehicle, details: dict[str, Any]
    ) -> tuple[int, str | None]:
        cargo_route = self.geo.route_metrics(
            self._best_location(cargo.from_address, cargo.from_city),
            self._best_location(cargo.to_address, cargo.to_city),
        )
        vehicle_route = self.geo.route_metrics(
            self._best_location(vehicle.current_address, vehicle.current_city),
            self._best_location(vehicle.target_address, vehicle.target_city),
        )
        if not cargo_route:
            details["route_alignment"]["verdict"] = "cargo_missing"
            return 0, None
        details["route_alignment"]["cargo_route_km"] = self._rounded_distance(
            cargo_route["distance_km"]
        )
        details["route_alignment"]["cargo_distance_source"] = cargo_route.get(
            "distance_source"
        )
        details["route_alignment"]["cargo_origin_coordinate"] = self._coordinate_payload(
            cargo_route, "origin"
        )
        details["route_alignment"][
            "cargo_destination_coordinate"
        ] = self._coordinate_payload(cargo_route, "destination")
        details["route_alignment"]["cargo_origin_source"] = cargo_route.get(
            "origin_source"
        )
        details["route_alignment"]["cargo_destination_source"] = cargo_route.get(
            "destination_source"
        )
        details["route_alignment"]["cargo_duration_minutes"] = self._rounded_duration(
            cargo_route.get("duration_minutes")
        )
        details["route_alignment"]["cargo_bearing_degree"] = round(
            cargo_route["bearing_degree"], 1
        )
        if not vehicle_route:
            details["route_alignment"]["verdict"] = "driver_missing"
            return 0, None

        delta = bearing_delta_degrees(
            cargo_route["bearing_degree"], vehicle_route["bearing_degree"]
        )
        details["route_alignment"].update(
            {
                "driver_route_km": self._rounded_distance(vehicle_route["distance_km"]),
                "driver_distance_source": vehicle_route.get("distance_source"),
                "driver_origin_coordinate": self._coordinate_payload(
                    vehicle_route, "origin"
                ),
                "driver_destination_coordinate": self._coordinate_payload(
                    vehicle_route, "destination"
                ),
                "driver_origin_source": vehicle_route.get("origin_source"),
                "driver_destination_source": vehicle_route.get("destination_source"),
                "driver_duration_minutes": self._rounded_duration(
                    vehicle_route.get("duration_minutes")
                ),
                "driver_bearing_degree": round(vehicle_route["bearing_degree"], 1),
                "bearing_delta_degree": round(delta, 1),
            }
        )

        pickup_verdict = details["pickup"].get("verdict")
        destination_verdict = details["destination"].get("verdict")
        if pickup_verdict in {"exact", "near", "acceptable"} and delta <= 25:
            details["route_alignment"]["verdict"] = "same_direction"
            return 8, "行驶方向一致"
        if delta <= 45 and destination_verdict in {
            "exact",
            "near",
            "route_near",
            "route_acceptable",
            "similar_direction",
        }:
            details["route_alignment"]["verdict"] = "similar_direction"
            return 5, "路线方向相近"
        if delta >= 120 and destination_verdict not in {"exact", "near"}:
            details["route_alignment"]["verdict"] = "opposite"
            return -10, "路线方向相反"

        details["route_alignment"]["verdict"] = "uncertain"
        return 0, None

    def _score_detour_cost(
        self, cargo: Cargo, vehicle: Vehicle, details: dict[str, Any]
    ) -> tuple[int, str | None]:
        metrics = self.geo.route_detour_metrics(
            self._best_location(vehicle.current_address, vehicle.current_city),
            self._best_location(vehicle.target_address, vehicle.target_city),
            self._best_location(cargo.from_address, cargo.from_city),
            self._best_location(cargo.to_address, cargo.to_city),
        )
        if not metrics:
            details["detour"]["verdict"] = "missing"
            return 0, None

        detour_km = float(metrics["detour_km"] or 0)
        detour_ratio = metrics.get("detour_ratio")
        details["detour"].update(
            {
                "direct_driver_route_km": self._rounded_distance(
                    metrics.get("direct_driver_route_km")
                ),
                "with_cargo_route_km": self._rounded_distance(
                    metrics.get("with_cargo_route_km")
                ),
                "pickup_leg_km": self._rounded_distance(metrics.get("pickup_leg_km")),
                "cargo_leg_km": self._rounded_distance(metrics.get("cargo_leg_km")),
                "finish_leg_km": self._rounded_distance(metrics.get("finish_leg_km")),
                "detour_km": self._rounded_distance(detour_km),
                "detour_ratio": round(float(detour_ratio), 3)
                if detour_ratio is not None
                else None,
                "sources": {
                    "direct": metrics.get("direct_source"),
                    "pickup": metrics.get("pickup_source"),
                    "cargo": metrics.get("cargo_source"),
                    "finish": metrics.get("finish_source"),
                },
            }
        )

        if detour_km <= DETOUR_NEAR_KM:
            details["detour"]["verdict"] = "low"
            return 8, f"绕行成本低{detour_km:.0f}km"
        if detour_km <= DETOUR_ACCEPTABLE_KM and (
            detour_ratio is None or float(detour_ratio) <= DETOUR_MAX_RATIO
        ):
            details["detour"]["verdict"] = "acceptable"
            return 4, f"绕行可接受{detour_km:.0f}km"
        if detour_ratio is not None and float(detour_ratio) >= 0.75:
            details["detour"]["verdict"] = "high"
            return -18, f"绕行过高{detour_km:.0f}km"

        details["detour"]["verdict"] = "medium"
        return -6, f"绕行偏高{detour_km:.0f}km"

    @staticmethod
    def _city_match(left: str, right: str) -> bool:
        left = left.replace("市", "").replace("县", "")
        right = right.replace("市", "").replace("县", "")
        return left in right or right in left

    @staticmethod
    def _location(address: str | None, city: str | None) -> str | None:
        return (address or city or "").strip() or None

    def _best_location(self, address: str | None, city: str | None) -> str | None:
        address_text = (address or "").strip()
        city_text = (city or "").strip()
        if address_text and self.geo.point(address_text):
            return address_text
        return city_text or address_text or None

    @staticmethod
    def _route_passes_destination(route_pass: dict[str, float] | None, max_km: float) -> bool:
        if not route_pass:
            return False
        return (
            route_pass["off_route_km"] <= max_km
            and -0.05 <= route_pass["position_ratio"] <= 1.05
        )

    @classmethod
    def _truck_type_match(
        cls, required: str | None, vehicle_type: str | None
    ) -> tuple[bool | None, set[str], set[str]]:
        return truck_type_match(required, vehicle_type)

    @staticmethod
    def _normalize_truck_type(value: str | None) -> str:
        return normalize_truck_type(value)

    @classmethod
    def _truck_type_tags(cls, normalized_value: str) -> set[str]:
        return truck_type_tags(normalized_value)

    @staticmethod
    def _length_value(value: str | None) -> float | None:
        if not value:
            return None
        text = str(value).strip()
        chinese_decimal = re.search(r"(?P<major>\d{1,2})\s*米\s*(?P<minor>\d{1,2})(?!\d)", text)
        if chinese_decimal:
            return float(f"{chinese_decimal.group('major')}.{chinese_decimal.group('minor')}")
        match = re.search(r"\d+(?:\.\d+)?", text)
        return float(match.group()) if match else None

    @staticmethod
    def _small_truck_length_overqualified(
        cargo_length: float,
        vehicle_length: float,
    ) -> bool:
        if cargo_length <= 4.2 and vehicle_length > 4.5:
            return True
        return cargo_length <= 6.8 and vehicle_length >= 13

    @staticmethod
    def _rounded_distance(value: float | None) -> float | None:
        return round(value, 1) if value is not None else None

    @staticmethod
    def _rounded_duration(value: float | None) -> float | None:
        return round(value, 0) if value is not None else None

    @staticmethod
    def _datetime_payload(value: datetime | None) -> str | None:
        return value.isoformat(timespec="minutes") if value else None

    @staticmethod
    def _coordinate_payload(metrics: dict[str, Any], prefix: str) -> dict[str, float] | None:
        lng = metrics.get(f"{prefix}_lng")
        lat = metrics.get(f"{prefix}_lat")
        if lng is None or lat is None:
            return None
        return {"lng": round(float(lng), 6), "lat": round(float(lat), 6)}

    @staticmethod
    def _business_completeness(cargo: Cargo, vehicle: Vehicle) -> dict[str, Any]:
        cargo_completion = session_completion(
            "cargo",
            {
                "from_city": cargo.from_city,
                "from_address": cargo.from_address,
                "to_city": cargo.to_city,
                "to_address": cargo.to_address,
                "goods_name": cargo.goods_name,
                "weight_ton": cargo.weight_ton,
                "volume_cbm": cargo.volume_cbm,
                "load_time": cargo.load_time,
            },
        )
        vehicle_completion = session_completion(
            "driver",
            {
                "from_city": vehicle.current_city,
                "from_address": vehicle.current_address,
                "to_city": vehicle.target_city,
                "to_address": vehicle.target_address,
                "truck_length": vehicle.truck_length,
                "truck_type": vehicle.truck_type,
                "available_time": vehicle.available_time,
            },
        )
        missing_by_side = {
            "cargo": list(cargo_completion.get("missing_fields") or []),
            "vehicle": list(vehicle_completion.get("missing_fields") or []),
        }
        blocking_reasons = []
        if missing_by_side["cargo"]:
            blocking_reasons.append(f"货源缺{'、'.join(missing_by_side['cargo'][:3])}")
        if missing_by_side["vehicle"]:
            blocking_reasons.append(f"车源缺{'、'.join(missing_by_side['vehicle'][:3])}")
        reply_prompts = []
        if missing_by_side["cargo"]:
            reply_prompts.append(
                {
                    "target": "cargo",
                    "label": "货主",
                    "missing_fields": missing_by_side["cargo"],
                    "content": cargo_completion.get("suggested_reply"),
                }
            )
        if missing_by_side["vehicle"]:
            reply_prompts.append(
                {
                    "target": "driver",
                    "label": "司机",
                    "missing_fields": missing_by_side["vehicle"],
                    "content": vehicle_completion.get("suggested_reply"),
                }
            )
        return {
            "cargo": {
                "completion_percent": cargo_completion.get("completion_percent", 0),
                "is_complete": bool(cargo_completion.get("is_complete")),
                "missing_fields": missing_by_side["cargo"],
                "suggested_reply": cargo_completion.get("suggested_reply"),
            },
            "vehicle": {
                "completion_percent": vehicle_completion.get("completion_percent", 0),
                "is_complete": bool(vehicle_completion.get("is_complete")),
                "missing_fields": missing_by_side["vehicle"],
                "suggested_reply": vehicle_completion.get("suggested_reply"),
            },
            "ready_for_notice": not blocking_reasons,
            "blocking_reasons": blocking_reasons,
            "reply_prompts": [
                item for item in reply_prompts if str(item.get("content") or "").strip()
            ],
        }


def mark_match_superseded(
    match: MatchRecord,
    close_reason: str,
    *,
    closed_by: str = "system",
) -> None:
    match.status = "superseded"
    match.reason = f"{match.reason or ''}；{close_reason}".strip("；")
    match.closed_by = closed_by
    match.close_reason = close_reason
    match.closed_at = datetime.now(UTC).replace(tzinfo=None)
    db = object_session(match)
    if db is not None and match.id is not None:
        close_match_terminal_follow_ups(db, match.id)


def close_match_terminal_follow_ups(db: Session, match_id: int) -> int:
    marker = f"match:{match_id}:"
    follow_ups = db.scalars(
        select(FollowUp).where(
            FollowUp.status == "open",
            or_(
                FollowUp.follow_type.in_(
                    ["match_confirmed", "match_cancellation", "notice_blocked", "reply_failed"]
                ),
                (
                    (FollowUp.follow_type == "auto_reply")
                    & or_(
                        _content_contains_literal(f"{marker}cargo:missing_reply_draft"),
                        _content_contains_literal(f"{marker}driver:missing_reply_draft"),
                    )
                ),
            ),
            _content_contains_literal(marker),
        )
    ).all()
    return _complete_follow_ups(follow_ups)


def close_match_notice_follow_ups(db: Session, match_id: int) -> int:
    marker = f"match:{match_id}:"
    follow_ups = db.scalars(
        select(FollowUp).where(
            FollowUp.status == "open",
            or_(
                FollowUp.follow_type.in_(["notice_blocked", "reply_failed"]),
                (
                    (FollowUp.follow_type == "auto_reply")
                    & or_(
                        _content_contains_literal(f"{marker}cargo:missing_reply_draft"),
                        _content_contains_literal(f"{marker}driver:missing_reply_draft"),
                    )
                ),
            ),
            _content_contains_literal(marker),
        )
    ).all()
    return _complete_follow_ups(follow_ups)


def ensure_match_confirmed_follow_ups(
    db: Session,
    match: MatchRecord,
    cargo: Cargo | None = None,
    vehicle: Vehicle | None = None,
    *,
    cargo_content: str | None = None,
    driver_content: str | None = None,
) -> int:
    cargo = cargo or db.get(Cargo, match.cargo_id)
    vehicle = vehicle or db.get(Vehicle, match.vehicle_id)
    driver = vehicle.driver if vehicle else None
    route = "待确认线路"
    if cargo and (cargo.from_city or cargo.to_city):
        route = f"{cargo.from_city or '待确认'}到{cargo.to_city or '待确认'}"
    created = 0
    if cargo:
        created += _ensure_match_confirmed_follow_up(
            db,
            cargo.customer_id,
            match.id,
            "cargo",
            f"跟进货主确认装车：{route}",
            cargo_content or "匹配已确认，请跟进货主是否安排装车、车辆是否到位。",
        )
    if driver:
        created += _ensure_match_confirmed_follow_up(
            db,
            driver.customer_id,
            match.id,
            "driver",
            f"跟进司机确认承运：{route}",
            driver_content or "匹配已确认，请跟进司机是否接单、到场时间和装车联系信息。",
        )
    return created


def _ensure_match_confirmed_follow_up(
    db: Session,
    customer_id: int | None,
    match_id: int,
    target: str,
    title: str,
    content: str,
) -> int:
    if not customer_id:
        return 0
    marker = f"match:{match_id}:{target}:confirmed"
    legacy_marker = f"match:{match_id}:{target}"
    existing = db.scalar(
        select(FollowUp).where(
            FollowUp.customer_id == customer_id,
            FollowUp.status == "open",
            FollowUp.follow_type == "match_confirmed",
            or_(
                _content_contains_literal(marker),
                _content_contains_literal(legacy_marker),
            ),
        )
    )
    if existing:
        return 0
    db.add(
        FollowUp(
            customer_id=customer_id,
            status="open",
            follow_type="match_confirmed",
            title=title,
            content=f"{content}\n{marker}",
            due_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=2),
        )
    )
    return 1


def _complete_follow_ups(follow_ups: list[FollowUp]) -> int:
    completed_at = datetime.now(UTC).replace(tzinfo=None)
    for follow_up in follow_ups:
        follow_up.status = "done"
        follow_up.completed_at = completed_at
    return len(follow_ups)


def _content_contains_literal(value: str):
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return FollowUp.content.like(f"%{escaped}%", escape="\\")
