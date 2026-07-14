import json
import re
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.services.match_notices import (
    build_match_notice,
    legacy_match_notice_fingerprint,
    match_notice_fingerprint,
)
from app.models import BusinessSession, Cargo, Customer, Driver, Vehicle, FollowUp, MatchRecord, Message
from app.services.business_session_state import (
    ADDRESS_STATE_FIELDS,
    NUMERIC_STATE_FIELDS,
    coerce_positive_number as _coerce_positive_number,
    sanitize_numeric_state_fields as _sanitize_numeric_state_fields,
)
from app.services.matching_service import (
    MatchingService,
    close_match_notice_follow_ups,
    close_match_terminal_follow_ups,
    ensure_match_confirmed_follow_ups,
    mark_match_superseded,
)
from app.services.message_classifier import MessageClassifier
from app.services.session_completion import session_completion


class BusinessSessionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def apply_message(self, message: Message) -> None:
        if not message.customer_id or message.sender_type != "customer":
            return
        self.apply_classification(
            customer_id=message.customer_id,
            classification=message.classification,
            parsed_result=message.parsed_result,
            last_message_id=message.id,
        )

    def reset_message_outputs(self, message_id: int) -> dict[str, int]:
        sessions = self.db.scalars(
            select(BusinessSession).where(
                or_(
                    BusinessSession.last_message_id == message_id,
                    func.json_extract(
                        BusinessSession.state,
                        "$._generated_by_message_id",
                    )
                    == message_id,
                )
            )
        ).all()
        deleted = {
            "sessions": 0,
            "cargo": 0,
            "vehicles": 0,
            "matches": 0,
            "follow_ups": 0,
        }
        cargo_ids: set[int] = set()
        vehicle_ids: set[int] = set()
        for session in sessions:
            state = session.state or {}
            if state.get("_generated_by_message_id") not in {message_id, None}:
                continue
            if state.get("_cargo_id"):
                cargo_ids.add(int(state["_cargo_id"]))
            for cargo_id in state.get("_cargo_ids") or []:
                cargo_ids.add(int(cargo_id))
            for cargo_id in (state.get("_cargo_id_by_batch_item") or {}).values():
                cargo_ids.add(int(cargo_id))
            if state.get("_vehicle_id"):
                vehicle_ids.add(int(state["_vehicle_id"]))
            for vehicle_id in state.get("_vehicle_ids") or []:
                vehicle_ids.add(int(vehicle_id))
            for vehicle_id in (state.get("_vehicle_id_by_batch_item") or {}).values():
                vehicle_ids.add(int(vehicle_id))
            deleted["follow_ups"] += self._close_reprocessed_session_follow_ups(session)
            self.db.delete(session)
            deleted["sessions"] += 1

        if cargo_ids or vehicle_ids:
            match_stmt = select(MatchRecord)
            conditions = []
            if cargo_ids:
                conditions.append(MatchRecord.cargo_id.in_(cargo_ids))
            if vehicle_ids:
                conditions.append(MatchRecord.vehicle_id.in_(vehicle_ids))
            matches = self.db.scalars(match_stmt.where(or_(*conditions))).all()
            for match in matches:
                if match.status in {"confirmed", "completed"}:
                    continue
                self.db.delete(match)
                deleted["matches"] += 1

        for cargo_id in cargo_ids:
            cargo = self.db.get(Cargo, cargo_id)
            protected_match_count = (
                self.db.scalar(
                    select(func.count())
                    .select_from(MatchRecord)
                    .where(
                        MatchRecord.cargo_id == cargo_id,
                        MatchRecord.status.in_(["confirmed", "completed"]),
                    )
                )
                or 0
            )
            if (
                cargo
                and cargo.status in {"collecting", "pending_match", "active", "matched"}
                and protected_match_count == 0
            ):
                self.db.delete(cargo)
                deleted["cargo"] += 1
        for vehicle_id in vehicle_ids:
            vehicle = self.db.get(Vehicle, vehicle_id)
            if vehicle and vehicle.status in {"available", "offline"}:
                self.db.delete(vehicle)
                deleted["vehicles"] += 1
        self.db.flush()
        return deleted

    def _close_reprocessed_session_follow_ups(self, session: BusinessSession) -> int:
        follow_ups = self.db.scalars(
            select(FollowUp)
            .where(
                FollowUp.customer_id == session.customer_id,
                FollowUp.status == "open",
                FollowUp.follow_type.in_(
                    ["session_ready", "session_missing", "auto_reply"]
                ),
                or_(
                    FollowUp.content == f"business_session:{session.id}",
                    self._content_contains_literal(self._session_missing_marker(session.id)),
                    self._content_contains_literal(
                        self._session_missing_auto_reply_marker(session.id)
                    ),
                ),
            )
            .order_by(FollowUp.id.asc())
        ).all()
        completed_at = datetime.now(UTC).replace(tzinfo=None)
        for follow_up in follow_ups:
            if (
                follow_up.follow_type == "auto_reply"
                and len(self._auto_reply_marker_session_ids(follow_up.content or "")) > 1
                and self._sync_grouped_auto_reply_draft(
                    follow_up,
                    completed_at,
                    excluded_session_ids={session.id},
                )
                and follow_up.status == "open"
            ):
                continue
            follow_up.status = "done"
            follow_up.completed_at = completed_at
            follow_up.content = (
                f"{follow_up.content or ''}\n消息重算已替换该会话输出，旧待办关闭。"
            ).strip()
        return len(follow_ups)

    def apply_classification(
        self,
        *,
        customer_id: int,
        classification: str | None,
        parsed_result: dict[str, Any] | None,
        last_message_id: int | None = None,
    ) -> None:
        parsed = _sanitize_numeric_state_fields(dict(parsed_result or {}))
        batch_items = parsed.get("batch_items")
        if isinstance(batch_items, list) and batch_items:
            self._apply_batch_items(customer_id, batch_items, last_message_id)
            return
        if classification == "cargo":
            self._apply_cargo(customer_id, last_message_id, parsed)
        elif classification == "driver":
            self._apply_driver(customer_id, last_message_id, parsed)
        elif classification == "update":
            self._apply_update(customer_id, last_message_id, parsed)
        elif classification == "confirm":
            if self._apply_match_confirmation(customer_id, last_message_id):
                self.db.commit()
        elif classification == "complete":
            if self._apply_match_completion(
                customer_id,
                last_message_id,
                str(parsed.get("reason") or "").strip() or None,
            ):
                self.db.commit()
        elif classification == "cancel":
            if self._apply_business_cancellation(
                customer_id,
                last_message_id,
                str(parsed.get("reason") or "").strip() or None,
            ):
                self.db.commit()
        elif classification == "reject":
            if self._apply_match_rejection(
                customer_id,
                last_message_id,
                str(parsed.get("reason") or "").strip() or None,
            ):
                self.db.commit()

    def _apply_batch_items(
        self,
        customer_id: int,
        batch_items: list[Any],
        last_message_id: int | None,
    ) -> None:
        for index, item in enumerate(batch_items, 1):
            if not isinstance(item, dict):
                continue
            item_classification = str(item.get("classification") or "").strip()
            item_parsed = item.get("parsed_result")
            if not item_classification and any(
                item.get(field) not in (None, "", [], {})
                for field in (
                    "from_city",
                    "from_address",
                    "to_city",
                    "to_address",
                    "goods_name",
                    "weight_ton",
                    "volume_cbm",
                    "truck_type",
                    "truck_length",
                )
            ):
                item_classification = "driver" if item.get("plate_number") else "cargo"
            if item_classification and not isinstance(item_parsed, dict):
                item_parsed = item
            if item_classification not in {"cargo", "driver", "update"}:
                continue
            if not isinstance(item_parsed, dict) or not item_parsed:
                continue
            self.apply_classification(
                customer_id=customer_id,
                classification=item_classification,
                parsed_result={
                    **{
                        key: value
                        for key, value in item_parsed.items()
                        if key not in {"batch_items", "batch_count", "batch_message"}
                    },
                    "_batch_item_index": index,
                },
                last_message_id=last_message_id,
            )

    def _apply_match_rejection(
        self, customer_id: int, last_message_id: int | None, reason: str | None
    ) -> bool:
        match_context = self._latest_notified_match_for_customer(
            customer_id,
            statuses=["recommended"],
            message_text=self._reply_identity_text(last_message_id, reason),
        )
        if not match_context:
            return False
        match, target = match_context
        now = datetime.now(UTC).isoformat()
        details = dict(match.details or {})
        rejections = dict(details.get("rejections") or {})
        rejections[target] = {
            "customer_id": customer_id,
            "message_id": last_message_id,
            "reason": reason,
            "rejected_at": now,
        }
        details["rejections"] = rejections
        notices = dict(details.get("notices") or {})
        notice = dict(notices.get(target) or {})
        notice["rejected_at"] = now
        notice["rejection_message_id"] = last_message_id
        if reason:
            notice["rejection_reason"] = reason
        notices[target] = notice
        details["notices"] = notices
        match.details = details
        match.status = "rejected"
        if reason:
            match.reason = f"{match.reason or ''}；{target}回复拒绝：{reason}".strip("；")
        else:
            match.reason = f"{match.reason or ''}；{target}回复拒绝".strip("；")

        self._release_rejected_match_resources(match)
        close_match_terminal_follow_ups(self.db, match.id)
        self.db.flush()
        return True

    def _apply_business_cancellation(
        self, customer_id: int, last_message_id: int | None, reason: str | None
    ) -> bool:
        message_text = self._reply_identity_text(last_message_id, reason)
        confirmed = self._latest_match_for_customer(
            customer_id,
            statuses=["confirmed"],
            require_notice=False,
            message_text=message_text,
        )
        if confirmed:
            match, target = confirmed
            self._ensure_match_cancellation_follow_up(
                customer_id,
                match.id,
                target,
                reason,
                last_message_id,
            )
            self.db.flush()
            return True

        if self._customer_has_stale_delivered_open_match(customer_id, message_text):
            return False

        targeted_driver_match = self._targeted_open_driver_match_for_cancellation(
            customer_id,
            message_text,
        )
        if targeted_driver_match:
            match, target = targeted_driver_match
            self._cancel_match_bound_vehicle(match, target, customer_id, reason, last_message_id)
            self._close_active_vehicle_sessions(customer_id, match.vehicle_id)
            self.db.flush()
            return True

        cargo = self._latest_cargo(customer_id)
        driver = self._latest_driver(customer_id)
        latest_cargo_at = cargo.updated_at if cargo else None
        latest_driver_at = driver.updated_at if driver else None
        if cargo and cargo.status in {"collecting", "pending_match", "matched"} and (
            not driver
            or driver.status not in {"available", "offline"}
            or (latest_cargo_at and latest_driver_at and latest_cargo_at >= latest_driver_at)
        ):
            self._cancel_active_cargo(cargo, reason, last_message_id)
            self._close_active_cargo_sessions(customer_id, cargo.id)
            self.db.flush()
            return True

        if driver and driver.status in {"available", "offline"}:
            self._cancel_active_driver(driver, reason, last_message_id)
            self._close_active_sessions(customer_id, "driver")
            self.db.flush()
            return True

        return False

    def _customer_has_stale_delivered_open_match(
        self,
        customer_id: int,
        message_text: str | None,
    ) -> bool:
        cargo_ids = [
            item
            for item in self.db.scalars(
                select(Cargo.id).where(Cargo.customer_id == customer_id)
            ).all()
        ]
        driver_ids = [
            item
            for item in self.db.scalars(
                select(Driver.id).where(Driver.customer_id == customer_id)
            ).all()
        ]
        vehicle_ids = [
            item
            for item in self.db.scalars(
                select(Vehicle.id).where(Vehicle.driver_id.in_(driver_ids))
            ).all()
        ] if driver_ids else []
        if not cargo_ids and not vehicle_ids:
            return False
        conditions = []
        if cargo_ids:
            conditions.append(MatchRecord.cargo_id.in_(cargo_ids))
        if vehicle_ids:
            conditions.append(MatchRecord.vehicle_id.in_(vehicle_ids))
        matches = self.db.scalars(
            select(MatchRecord).where(
                MatchRecord.status == "recommended",
                or_(*conditions),
            )
        ).all()
        candidates: list[tuple[MatchRecord, str]] = []
        for match in matches:
            if match.cargo_id in cargo_ids and self._notice_has_stale_delivery(match, "cargo"):
                candidates.append((match, "cargo"))
            if match.vehicle_id in vehicle_ids and self._notice_has_stale_delivery(match, "driver"):
                candidates.append((match, "driver"))
        if not candidates:
            return False
        if message_text:
            return self._match_candidate_by_message_identity(candidates, message_text) is not None
        return len(candidates) == 1

    def _targeted_open_driver_match_for_cancellation(
        self,
        customer_id: int,
        message_text: str | None,
    ) -> tuple[MatchRecord, str] | None:
        if not message_text:
            return None
        driver_ids = [
            item
            for item in self.db.scalars(
                select(Driver.id).where(Driver.customer_id == customer_id)
            ).all()
        ]
        if not driver_ids:
            return None
        vehicle_ids = [
            item
            for item in self.db.scalars(
                select(Vehicle.id).where(Vehicle.driver_id.in_(driver_ids))
            ).all()
        ]
        if not vehicle_ids:
            return None
        matches = self.db.scalars(
            select(MatchRecord)
            .where(
                MatchRecord.vehicle_id.in_(vehicle_ids),
                MatchRecord.status == "recommended",
            )
            .order_by(MatchRecord.updated_at.desc(), MatchRecord.id.desc())
            .limit(50)
        ).all()
        candidates = [
            (match, "driver")
            for match in matches
        ]
        if len(candidates) == 1:
            if len(vehicle_ids) > 1:
                return candidates[0]
            return None
        if not candidates:
            return None
        return self._match_candidate_by_message_identity(candidates, message_text)

    def _cancel_match_bound_vehicle(
        self,
        match: MatchRecord,
        target: str,
        customer_id: int | None,
        reason: str | None,
        last_message_id: int | None,
    ) -> None:
        vehicle = self.db.get(Vehicle, match.vehicle_id)
        if vehicle:
            vehicle.status = "offline"
            if vehicle.driver:
                vehicle.driver.remark = self._append_remark(
                    vehicle.driver.remark,
                    "聊天设置车辆下线",
                    reason,
                )
        self._mark_match_cancelled(
            match,
            target=target,
            customer_id=customer_id,
            reason=reason,
            last_message_id=last_message_id,
        )
        cargo = self.db.get(Cargo, match.cargo_id)
        if cargo and cargo.status == "matched" and not self._has_active_match_for_cargo(match):
            cargo.status = "pending_match"

    def _cancel_active_cargo(
        self, cargo: Cargo, reason: str | None, last_message_id: int | None
    ) -> None:
        cargo.status = "cancelled"
        cargo.remark = self._append_remark(cargo.remark, "聊天取消货源", reason)
        matches = self.db.scalars(
            select(MatchRecord).where(
                MatchRecord.cargo_id == cargo.id,
                MatchRecord.status == "recommended",
            )
        ).all()
        for match in matches:
            self._mark_match_cancelled(
                match,
                target="cargo",
                customer_id=cargo.customer_id,
                reason=reason,
                last_message_id=last_message_id,
            )

    def _cancel_active_driver(
        self, driver: Driver, reason: str | None, last_message_id: int | None
    ) -> None:
        driver.status = "offline"
        driver.remark = self._append_remark(driver.remark, "聊天设置司机下线", reason)
        driver_vehicle_ids = select(Vehicle.id).where(Vehicle.driver_id == driver.id)
        matches = self.db.scalars(
            select(MatchRecord).where(
                MatchRecord.vehicle_id.in_(driver_vehicle_ids),
                MatchRecord.status == "recommended",
            )
        ).all()
        for match in matches:
            self._mark_match_cancelled(
                match,
                target="driver",
                customer_id=driver.customer_id,
                reason=reason,
                last_message_id=last_message_id,
            )
            cargo = self.db.get(Cargo, match.cargo_id)
            if cargo and cargo.status == "matched" and not self._has_active_match_for_cargo(match):
                cargo.status = "pending_match"

    @staticmethod
    def _append_remark(current: str | None, title: str, reason: str | None) -> str:
        value = title if not reason else f"{title}：{reason}"
        if not current:
            return value
        if value in current:
            return current
        return f"{current}\n{value}"

    def _mark_match_cancelled(
        self,
        match: MatchRecord,
        *,
        target: str,
        customer_id: int | None,
        reason: str | None,
        last_message_id: int | None,
    ) -> None:
        now = datetime.now(UTC).isoformat()
        details = dict(match.details or {})
        cancellations = dict(details.get("cancellations") or {})
        cancellations[target] = {
            "customer_id": customer_id,
            "message_id": last_message_id,
            "reason": reason,
            "cancelled_at": now,
        }
        details["cancellations"] = cancellations
        match.details = details
        label = "货主取消" if target == "cargo" else "司机不可用"
        close_reason = f"{label}{f'：{reason}' if reason else ''}"
        mark_match_superseded(match, close_reason)

    def _ensure_match_cancellation_follow_up(
        self,
        customer_id: int,
        match_id: int,
        target: str,
        reason: str | None,
        last_message_id: int | None,
    ) -> None:
        marker = f"match:{match_id}:{target}:cancellation"
        existing = self.db.scalar(
            select(FollowUp)
            .where(
                FollowUp.customer_id == customer_id,
                FollowUp.follow_type == "match_cancellation",
                self._content_contains_literal(marker),
            )
            .limit(1)
        )
        content = (
            f"客户在已确认运输中反馈取消/不可用，请人工确认是否改派、取消或结算。\n"
            f"原因：{reason or '未说明'}\n"
            f"消息ID：{last_message_id or '-'}\n"
            f"{marker}"
        )
        if existing:
            existing.status = "open"
            existing.title = f"运输变更待处理：匹配#{match_id}"
            existing.content = content
            existing.due_at = datetime.now(UTC).replace(tzinfo=None)
            existing.completed_at = None
            return
        self.db.add(
            FollowUp(
                customer_id=customer_id,
                status="open",
                follow_type="match_cancellation",
                title=f"运输变更待处理：匹配#{match_id}",
                content=content,
                due_at=datetime.now(UTC).replace(tzinfo=None),
            )
        )

    def _close_active_sessions(self, customer_id: int, session_type: str) -> None:
        sessions = self.db.scalars(
            select(BusinessSession).where(
                BusinessSession.customer_id == customer_id,
                BusinessSession.session_type == session_type,
                BusinessSession.status.in_(["collecting", "ready"]),
            )
        ).all()
        for session in sessions:
            session.status = "closed"
            self._close_session_ready_follow_ups(session)
            self._close_session_missing_follow_ups(session)

    def _close_active_cargo_sessions(self, customer_id: int, cargo_id: int | None) -> None:
        if not cargo_id:
            return
        sessions = self.db.scalars(
            select(BusinessSession).where(
                BusinessSession.customer_id == customer_id,
                BusinessSession.session_type == "cargo",
                BusinessSession.status.in_(["collecting", "ready"]),
            )
        ).all()
        cargo = self.db.get(Cargo, cargo_id)
        matched_sessions: list[BusinessSession] = []
        for session in sessions:
            state = session.state or {}
            if cargo_id in self._cargo_ids_from_session_state(state):
                matched_sessions.append(session)
        if not matched_sessions and cargo:
            matched_sessions = [
                session
                for session in sessions
                if self._cargo_session_matches_cargo(session, cargo)
            ]
        for session in matched_sessions:
            session.status = "closed"
            self._close_session_ready_follow_ups(session)
            self._close_session_missing_follow_ups(session)

    def _cargo_session_matches_cargo(
        self,
        session: BusinessSession,
        cargo: Cargo,
    ) -> bool:
        state = session.state or {}
        route_matches = 0
        detail_matches = 0
        for existing, incoming in (
            (cargo.from_city, state.get("from_city")),
            (cargo.from_address, state.get("from_address")),
            (cargo.to_city, state.get("to_city")),
            (cargo.to_address, state.get("to_address")),
        ):
            if existing in (None, "") or incoming in (None, ""):
                continue
            if self._field_conflicts(existing, incoming):
                return False
            route_matches += 1
        for existing, incoming in (
            (cargo.goods_name, state.get("goods_name")),
            (cargo.weight_ton, state.get("weight_ton")),
            (cargo.volume_cbm, state.get("volume_cbm")),
        ):
            if existing in (None, "") or incoming in (None, ""):
                continue
            if self._field_conflicts(existing, incoming):
                return False
            detail_matches += 1
        return route_matches >= 2 or (route_matches >= 1 and detail_matches >= 1)

    def _close_active_vehicle_sessions(self, customer_id: int, vehicle_id: int | None) -> None:
        if not vehicle_id:
            return
        vehicle = self.db.get(Vehicle, vehicle_id)
        if not vehicle or not vehicle.driver or vehicle.driver.customer_id != customer_id:
            return
        sessions = self.db.scalars(
            select(BusinessSession).where(
                BusinessSession.customer_id == customer_id,
                BusinessSession.session_type == "driver",
                BusinessSession.status.in_(["collecting", "ready"]),
            )
        ).all()
        for session in sessions:
            if not self._driver_session_matches_vehicle(session, vehicle):
                continue
            session.status = "closed"
            self._close_session_ready_follow_ups(session)
            self._close_session_missing_follow_ups(session)

    def _driver_session_matches_vehicle(
        self,
        session: BusinessSession,
        vehicle: Vehicle,
    ) -> bool:
        state = session.state or {}
        if vehicle.id in self._vehicle_ids_from_session_state(state):
            return True
        plate = state.get("plate_number")
        if plate and vehicle.plate_number and not self._field_conflicts(
            vehicle.plate_number,
            plate,
        ):
            return True

        route_matches = 0
        detail_matches = 0
        for existing, incoming in (
            (vehicle.current_city, state.get("from_city") or state.get("current_city")),
            (vehicle.current_address, state.get("from_address") or state.get("current_address")),
            (vehicle.target_city, state.get("to_city") or state.get("target_city")),
            (vehicle.target_address, state.get("to_address") or state.get("target_address")),
        ):
            if existing in (None, "") or incoming in (None, ""):
                continue
            if self._field_conflicts(existing, incoming):
                return False
            route_matches += 1
        for existing, incoming in (
            (vehicle.truck_type, state.get("truck_type")),
            (vehicle.truck_length, state.get("truck_length")),
            (vehicle.capacity_ton, state.get("capacity_ton") or state.get("weight_ton")),
        ):
            if existing in (None, "") or incoming in (None, ""):
                continue
            if self._field_conflicts(existing, incoming):
                return False
            detail_matches += 1
        return detail_matches >= 2 or (route_matches >= 1 and detail_matches >= 1)

    @staticmethod
    def _cargo_ids_from_session_state(state: dict[str, Any]) -> set[int]:
        raw_ids: list[Any] = [state.get("_cargo_id")]
        raw_ids.extend(state.get("_cargo_ids") or [])
        batch_map = state.get("_cargo_id_by_batch_item")
        if isinstance(batch_map, dict):
            raw_ids.extend(batch_map.values())
        cargo_ids: set[int] = set()
        for raw_id in raw_ids:
            try:
                cargo_ids.add(int(raw_id))
            except (TypeError, ValueError):
                continue
        return cargo_ids

    @staticmethod
    def _vehicle_ids_from_session_state(state: dict[str, Any]) -> set[int]:
        raw_ids: list[Any] = [state.get("_vehicle_id")]
        raw_ids.extend(state.get("_vehicle_ids") or [])
        batch_map = state.get("_vehicle_id_by_batch_item")
        if isinstance(batch_map, dict):
            raw_ids.extend(batch_map.values())
        vehicle_ids: set[int] = set()
        for raw_id in raw_ids:
            try:
                vehicle_ids.add(int(raw_id))
            except (TypeError, ValueError):
                continue
        return vehicle_ids

    def _apply_match_completion(
        self, customer_id: int, last_message_id: int | None, reason: str | None
    ) -> bool:
        message_text = self._reply_identity_text(last_message_id, reason)
        match_context = self._latest_match_for_customer(
            customer_id,
            statuses=["confirmed"],
            require_notice=False,
            message_text=message_text,
        )
        if not match_context:
            return False
        match, target = match_context
        now = datetime.now(UTC).isoformat()
        details = dict(match.details or {})
        completions = dict(details.get("completions") or {})
        completions[target] = {
            "customer_id": customer_id,
            "message_id": last_message_id,
            "reason": reason,
            "completed_at": now,
        }
        details["completions"] = completions
        match.details = details
        match.status = "completed"
        if reason:
            match.reason = f"{match.reason or ''}；{target}回复完成：{reason}".strip("；")
        else:
            match.reason = f"{match.reason or ''}；{target}回复完成".strip("；")
        self._complete_match_resources(match)
        close_match_terminal_follow_ups(self.db, match.id)
        self.db.flush()
        return True

    def _complete_match_resources(self, match: MatchRecord) -> None:
        cargo = self.db.get(Cargo, match.cargo_id)
        vehicle = self.db.get(Vehicle, match.vehicle_id)
        if cargo:
            cargo.status = "completed"
        if vehicle:
            vehicle.status = "available"
            if cargo and cargo.to_city:
                vehicle.current_city = cargo.to_city
            if cargo and cargo.to_address:
                vehicle.current_address = cargo.to_address
            vehicle.target_city = None
            vehicle.target_address = None

    def _latest_notified_match_for_customer(
        self,
        customer_id: int,
        *,
        statuses: list[str],
        message_text: str | None = None,
    ) -> tuple[MatchRecord, str] | None:
        return self._latest_match_for_customer(
            customer_id,
            statuses=statuses,
            require_notice=True,
            message_text=message_text,
        )

    def _latest_match_for_customer(
        self,
        customer_id: int,
        *,
        statuses: list[str],
        require_notice: bool,
        message_text: str | None = None,
    ) -> tuple[MatchRecord, str] | None:
        cargo_ids = [
            item
            for item in self.db.scalars(
                select(Cargo.id).where(Cargo.customer_id == customer_id)
            ).all()
        ]
        driver_ids = [
            item
            for item in self.db.scalars(
                select(Driver.id).where(Driver.customer_id == customer_id)
            ).all()
        ]
        vehicle_ids = [
            item
            for item in self.db.scalars(
                select(Vehicle.id).where(Vehicle.driver_id.in_(driver_ids))
            ).all()
        ] if driver_ids else []
        if not cargo_ids and not vehicle_ids:
            return None

        conditions = []
        if cargo_ids:
            conditions.append(MatchRecord.cargo_id.in_(cargo_ids))
        if vehicle_ids:
            conditions.append(MatchRecord.vehicle_id.in_(vehicle_ids))

        matches = self.db.scalars(
            select(MatchRecord)
            .where(
                MatchRecord.status.in_(statuses),
                or_(*conditions),
            )
            .order_by(
                case(
                    (MatchRecord.status == "confirmed", 0),
                    else_=1,
                ),
                MatchRecord.updated_at.desc(),
                MatchRecord.id.desc(),
            )
            .limit(50)
        ).all()
        if require_notice:
            notified_candidates = []
            for match in matches:
                target = self._confirmation_target(match, cargo_ids, vehicle_ids)
                if not target:
                    continue
                notified_candidates.append((match, target))
            if not notified_candidates:
                return None
            if message_text:
                matched_candidate = self._match_candidate_by_message_identity(
                    notified_candidates,
                    message_text,
                )
                if matched_candidate:
                    return matched_candidate
            return max(
                notified_candidates,
                key=lambda item: self._target_notice_sort_key(item[0], item[1]),
            )
        candidates: list[tuple[MatchRecord, str]] = []
        for match in matches:
            target = self._match_customer_target(match, cargo_ids, vehicle_ids)
            if target:
                candidates.append((match, target))
        if not candidates:
            return None
        if message_text:
            matched_candidate = self._match_candidate_by_message_identity(
                candidates,
                message_text,
            )
            if matched_candidate:
                return matched_candidate
        return candidates[0]

    def _reply_identity_text(
        self,
        last_message_id: int | None,
        reason: str | None,
    ) -> str:
        values: list[str] = []
        if last_message_id:
            message = self.db.get(Message, last_message_id)
            if message:
                values.extend(
                    [
                        str(message.processed_content or ""),
                        str(message.content or ""),
                    ]
                )
        if reason:
            values.append(reason)
        return " ".join(value for value in values if value.strip())

    def _match_candidate_by_message_identity(
        self,
        candidates: list[tuple[MatchRecord, str]],
        message_text: str,
    ) -> tuple[MatchRecord, str] | None:
        compact_text = self._compact_identity_text(message_text)
        if not compact_text or len(candidates) <= 1:
            return None
        scored: list[tuple[int, int, int, tuple[MatchRecord, str]]] = []
        for index, candidate in enumerate(candidates):
            score, longest_fragment = self._match_identity_score(
                candidate[0],
                compact_text,
                candidates,
            )
            if score <= 0:
                continue
            scored.append((score, longest_fragment, -index, candidate))
        if not scored:
            return None
        scored.sort(reverse=True, key=lambda item: item[:3])
        if len(scored) > 1 and scored[0][:2] == scored[1][:2]:
            return None
        return scored[0][3]

    def _match_identity_score(
        self,
        match: MatchRecord,
        compact_text: str,
        candidates: list[tuple[MatchRecord, str]],
    ) -> tuple[int, int]:
        cargo = self.db.get(Cargo, match.cargo_id)
        vehicle = self.db.get(Vehicle, match.vehicle_id)
        score = 0
        longest_fragment = 0

        route = self._match_route_fragments(cargo, vehicle)
        if route:
            origin, destination = route
            if origin in compact_text and destination in compact_text:
                fragment_length = len(origin) + len(destination)
                score += 100 + fragment_length
                longest_fragment = max(longest_fragment, fragment_length)

        matched_fragments: set[str] = set()
        for fragment in self._match_distinguishing_fragments(cargo, vehicle):
            if fragment not in compact_text:
                continue
            matched_fragments.add(fragment)
            score += 50 + len(fragment)
            longest_fragment = max(longest_fragment, len(fragment))

        unique_fragments = self._unique_candidate_identity_fragments(candidates)
        for fragment in self._match_identity_fragments(cargo, vehicle):
            if fragment in matched_fragments:
                continue
            if fragment not in unique_fragments or fragment not in compact_text:
                continue
            score += 20 + len(fragment)
            longest_fragment = max(longest_fragment, len(fragment))

        return score, longest_fragment

    def _unique_candidate_identity_fragments(
        self,
        candidates: list[tuple[MatchRecord, str]],
    ) -> set[str]:
        fragment_counts: dict[str, int] = {}
        for match, _target in candidates:
            cargo = self.db.get(Cargo, match.cargo_id)
            vehicle = self.db.get(Vehicle, match.vehicle_id)
            for fragment in set(self._match_identity_fragments(cargo, vehicle)):
                fragment_counts[fragment] = fragment_counts.get(fragment, 0) + 1
        return {fragment for fragment, count in fragment_counts.items() if count == 1}

    @classmethod
    def _match_route_fragments(
        cls,
        cargo: Cargo | None,
        vehicle: Vehicle | None,
    ) -> tuple[str, str] | None:
        origin = cls._first_compact_value(
            cargo.from_city if cargo else None,
            cargo.from_address if cargo else None,
            vehicle.current_city if vehicle else None,
            vehicle.current_address if vehicle else None,
        )
        destination = cls._first_compact_value(
            cargo.to_city if cargo else None,
            cargo.to_address if cargo else None,
            vehicle.target_city if vehicle else None,
            vehicle.target_address if vehicle else None,
        )
        if origin and destination:
            return origin, destination
        return None

    @classmethod
    def _match_identity_fragments(
        cls,
        cargo: Cargo | None,
        vehicle: Vehicle | None,
    ) -> list[str]:
        values: list[Any] = []
        if cargo:
            values.extend(
                [
                    cargo.from_city,
                    cargo.from_address,
                    cargo.to_city,
                    cargo.to_address,
                    cargo.goods_name,
                ]
            )
        if vehicle:
            values.extend(
                [
                    vehicle.current_city,
                    vehicle.current_address,
                    vehicle.target_city,
                    vehicle.target_address,
                    vehicle.plate_number,
                    vehicle.truck_length,
                    vehicle.truck_type,
                    vehicle.driver.driver_name if vehicle.driver else None,
                ]
            )
        return cls._compact_identity_values(values)

    @classmethod
    def _match_distinguishing_fragments(
        cls,
        cargo: Cargo | None,
        vehicle: Vehicle | None,
    ) -> list[str]:
        values: list[Any] = []
        if cargo:
            values.append(cargo.goods_name)
        if vehicle:
            values.extend(
                [
                    vehicle.plate_number,
                    vehicle.truck_length,
                    vehicle.truck_type,
                    vehicle.driver.driver_name if vehicle.driver else None,
                ]
            )
        return cls._compact_identity_values(values, min_length=1)

    @classmethod
    def _first_compact_value(cls, *values: Any) -> str | None:
        for value in values:
            compact = cls._compact_identity_value(value)
            if compact:
                return compact
        return None

    @classmethod
    def _compact_identity_values(
        cls,
        values: list[Any],
        *,
        min_length: int = 2,
    ) -> list[str]:
        fragments: list[str] = []
        seen: set[str] = set()
        for value in values:
            fragment = cls._compact_identity_value(value, min_length=min_length)
            if not fragment or fragment in seen:
                continue
            seen.add(fragment)
            fragments.append(fragment)
        return fragments

    @classmethod
    def _compact_identity_value(
        cls,
        value: Any,
        *,
        min_length: int = 2,
    ) -> str | None:
        if value in (None, ""):
            return None
        text = cls._compact_identity_text(str(value))
        if text and len(text) >= min_length:
            return text
        return None

    @staticmethod
    def _compact_identity_text(text: str) -> str:
        return re.sub(r"[\s，。！？、,.!?；;：:（）()【】\[\]{}<>《》\"'“”‘’/\\\-]+", "", text or "")

    def _release_rejected_match_resources(self, match: MatchRecord) -> None:
        cargo = self.db.get(Cargo, match.cargo_id)
        vehicle = self.db.get(Vehicle, match.vehicle_id)
        if cargo and cargo.status == "matched" and not self._has_active_match_for_cargo(match):
            cargo.status = "pending_match"
        if vehicle and vehicle.status == "on_trip":
            vehicle.status = "available"

    def _has_active_match_for_cargo(self, current_match: MatchRecord) -> bool:
        return bool(
            self.db.scalar(
                select(MatchRecord.id)
                .where(
                    MatchRecord.id != current_match.id,
                    MatchRecord.cargo_id == current_match.cargo_id,
                    MatchRecord.status.in_(["recommended", "confirmed"]),
                )
                .limit(1)
            )
        )

    def _close_match_confirmed_follow_ups(self, match_id: int) -> None:
        close_match_terminal_follow_ups(self.db, match_id)

    def _apply_match_confirmation(self, customer_id: int, last_message_id: int | None) -> bool:
        cargo_ids = [
            item
            for item in self.db.scalars(
                select(Cargo.id).where(Cargo.customer_id == customer_id)
            ).all()
        ]
        driver_ids = [
            item
            for item in self.db.scalars(
                select(Driver.id).where(Driver.customer_id == customer_id)
            ).all()
        ]
        vehicle_ids = [
            item
            for item in self.db.scalars(
                select(Vehicle.id).where(Vehicle.driver_id.in_(driver_ids))
            ).all()
        ] if driver_ids else []
        if not cargo_ids and not vehicle_ids:
            return False

        conditions = []
        if cargo_ids:
            conditions.append(MatchRecord.cargo_id.in_(cargo_ids))
        if vehicle_ids:
            conditions.append(MatchRecord.vehicle_id.in_(vehicle_ids))

        matches = self.db.scalars(
            select(MatchRecord)
            .where(
                MatchRecord.status.in_(["recommended", "confirmed"]),
                or_(*conditions),
            )
            .order_by(
                case(
                    (MatchRecord.status == "confirmed", 0),
                    else_=1,
                ),
                MatchRecord.updated_at.desc(),
                MatchRecord.id.desc(),
            )
            .limit(50)
        ).all()
        notified_candidates = []
        for match in matches:
            target = self._confirmation_target(match, cargo_ids, vehicle_ids)
            if not target:
                continue
            notified_candidates.append((match, target))
        pending_candidates = []
        for match, target in notified_candidates:
            details = dict(match.details or {})
            confirmations = dict(details.get("confirmations") or {})
            if confirmations.get(target):
                continue
            pending_candidates.append((match, target))
        if not pending_candidates:
            return False

        message_text = self._reply_identity_text(last_message_id, None)
        if message_text:
            matched_candidate = self._match_candidate_by_message_identity(
                notified_candidates,
                message_text,
            )
            if matched_candidate:
                if matched_candidate not in pending_candidates:
                    return False
                pending_candidates = [matched_candidate]

        for match, target in sorted(
            pending_candidates,
            key=lambda item: self._target_notice_sort_key(item[0], item[1]),
            reverse=True,
        ):
            details = dict(match.details or {})
            confirmations = dict(details.get("confirmations") or {})
            confirmations[target] = {
                "customer_id": customer_id,
                "message_id": last_message_id,
                "confirmed_at": datetime.now(UTC).isoformat(),
            }
            details["confirmations"] = confirmations
            notices = dict(details.get("notices") or {})
            notice = dict(notices.get(target) or {})
            notice["confirmed_at"] = confirmations[target]["confirmed_at"]
            notice["confirmation_message_id"] = last_message_id
            notices[target] = notice
            details["notices"] = notices
            match.details = details

            if {"cargo", "driver"}.issubset(confirmations.keys()) and match.status != "confirmed":
                self._confirm_match(match)
            self.db.flush()
            return True
        return False

    def _confirmation_notice_ready(self, match: MatchRecord, target: str) -> bool:
        notice = ((match.details or {}).get("notices") or {}).get(target)
        return self._notice_was_delivered_for_target(match, target, notice)

    @classmethod
    def _target_notice_sort_key(cls, match: MatchRecord, target: str) -> tuple[datetime, datetime, int]:
        updated_at = match.updated_at or match.recommended_at or datetime.min
        notice_time = cls._target_notice_time(match, target) or updated_at
        return notice_time, updated_at, match.id

    @staticmethod
    def _target_notice_time(match: MatchRecord, target: str) -> datetime | None:
        notice = ((match.details or {}).get("notices") or {}).get(target)
        return BusinessSessionService._notice_delivered_at(notice)

    @staticmethod
    def _notice_delivered_at(notice: Any) -> datetime | None:
        if not isinstance(notice, dict):
            return None
        for key in ("manual_sent_at", "sent_at", "updated_at"):
            value = notice.get(key)
            if not value:
                continue
            try:
                parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            except ValueError:
                continue
            if parsed.tzinfo:
                parsed = parsed.astimezone(UTC).replace(tzinfo=None)
            return parsed
        return None

    @staticmethod
    def _notice_was_delivered(notice: Any) -> bool:
        if not isinstance(notice, dict):
            return False
        if notice.get("status") in {"sent", "manual_sent"}:
            return True
        return bool(notice.get("message_id") or notice.get("manual") or notice.get("manual_sent_at"))

    def _notice_was_delivered_for_target(
        self,
        match: MatchRecord,
        target: str,
        notice: Any,
    ) -> bool:
        if not self._notice_was_delivered(notice):
            return False
        if not self._notice_is_current_for_target(match, target, notice):
            return False
        return True

    def _notice_has_stale_delivery(self, match: MatchRecord, target: str) -> bool:
        notice = ((match.details or {}).get("notices") or {}).get(target)
        return self._notice_was_delivered(notice) and not self._notice_is_current_for_target(
            match,
            target,
            notice,
        )

    def _notice_is_current_for_target(
        self,
        match: MatchRecord,
        target: str,
        notice: Any,
    ) -> bool:
        if not isinstance(notice, dict):
            return False
        fingerprint = notice.get("content_fingerprint") or legacy_match_notice_fingerprint(
            notice.get("content")
        )
        if not fingerprint:
            return True
        if target not in {"cargo", "driver"}:
            return False
        cargo = self.db.get(Cargo, match.cargo_id)
        vehicle = self.db.get(Vehicle, match.vehicle_id)
        driver = vehicle.driver if vehicle else None
        if cargo is None or driver is None:
            return False
        cargo_customer = self.db.get(Customer, cargo.customer_id) if cargo.customer_id else None
        driver_customer = self.db.get(Customer, driver.customer_id) if driver.customer_id else None
        current_content = build_match_notice(
            target,
            cargo,
            driver,
            match,
            cargo_customer,
            driver_customer,
        )
        current_fingerprint = match_notice_fingerprint(current_content)
        return bool(current_fingerprint and current_fingerprint == fingerprint)

    def _confirmation_target(
        self, match: MatchRecord, cargo_ids: list[int], vehicle_ids: list[int]
    ) -> str | None:
        if match.cargo_id in cargo_ids and self._confirmation_notice_ready(match, "cargo"):
            return "cargo"
        if match.vehicle_id in vehicle_ids and self._confirmation_notice_ready(match, "driver"):
            return "driver"
        return None

    @staticmethod
    def _match_customer_target(
        match: MatchRecord, cargo_ids: list[int], vehicle_ids: list[int]
    ) -> str | None:
        if match.vehicle_id in vehicle_ids:
            return "driver"
        if match.cargo_id in cargo_ids:
            return "cargo"
        return None

    def _confirm_match(self, match: MatchRecord) -> None:
        cargo = self.db.get(Cargo, match.cargo_id)
        vehicle = self.db.get(Vehicle, match.vehicle_id)
        match.status = "confirmed"
        if cargo:
            cargo.status = "matched"
        if vehicle:
            vehicle.status = "on_trip"
        close_match_notice_follow_ups(self.db, match.id)
        MatchingService(self.db).close_confirmed_transport_conflicts(
            cargo_id=match.cargo_id,
            vehicle_id=match.vehicle_id,
            preferred_match=match,
        )

        conflict_records = self.db.scalars(
            select(MatchRecord).where(
                MatchRecord.id != match.id,
                MatchRecord.status == "recommended",
                or_(
                    MatchRecord.cargo_id == match.cargo_id,
                    MatchRecord.vehicle_id == match.vehicle_id,
                ),
            )
        ).all()
        for record in conflict_records:
            mark_match_superseded(record, f"已由匹配#{match.id}确认")

        ensure_match_confirmed_follow_ups(
            self.db,
            match,
            cargo,
            vehicle,
            cargo_content="双方已在聊天中确认匹配，请跟进货主装车安排、车辆到位和装卸联系人。",
            driver_content="双方已在聊天中确认匹配，请跟进司机到场时间、装车联系人和在途状态。",
        )

    def _apply_cargo(
        self, customer_id: int, last_message_id: int | None, parsed: dict[str, Any]
    ) -> None:
        session = self._get_or_create_session(
            customer_id,
            last_message_id,
            "cargo",
            parsed,
        )
        state = {**(session.state or {}), **parsed}
        if last_message_id:
            state["_generated_by_message_id"] = last_message_id
        session.state = dict(state)
        session.status = self._next_session_status("cargo", state)
        session.last_message_id = last_message_id

        batch_item_index = state.get("_batch_item_index")
        cargo_id_by_batch_item = dict(state.get("_cargo_id_by_batch_item") or {})
        cargo = self._bound_cargo_from_state(customer_id, state)
        if cargo is None:
            cargo = Cargo(customer_id=customer_id, status="collecting")
            self.db.add(cargo)
            self.db.flush()
        state["_cargo_id"] = cargo.id
        if batch_item_index:
            cargo_id_by_batch_item[str(batch_item_index)] = cargo.id
            state["_cargo_id_by_batch_item"] = cargo_id_by_batch_item
        state["_cargo_ids"] = list(dict.fromkeys([*(state.get("_cargo_ids") or []), cargo.id]))
        session.state = dict(state)

        self._fill_cargo(cargo, state)
        self._sync_customer_from_state(customer_id, "cargo_owner", state)
        self.sync_session_follow_ups(session, state)
        self.db.flush()
        MatchingService(self.db).match_cargo(cargo.id, commit=False)
        self._sync_match_missing_notice_follow_ups_for_cargo(cargo)
        self.db.commit()

    def _apply_driver(
        self, customer_id: int, last_message_id: int | None, parsed: dict[str, Any]
    ) -> None:
        session = self._get_or_create_session(
            customer_id,
            last_message_id,
            "driver",
            parsed,
        )
        state = {**(session.state or {}), **parsed}
        if last_message_id:
            state["_generated_by_message_id"] = last_message_id
        session.state = dict(state)
        session.status = self._next_session_status("driver", state)
        session.last_message_id = last_message_id

        batch_item_index = state.get("_batch_item_index")
        vehicle_id_by_batch_item = dict(state.get("_vehicle_id_by_batch_item") or {})
        vehicle = self._bound_vehicle_from_state(customer_id, state)

        # 创建或查询 Driver
        driver = vehicle.driver if vehicle else None
        driver_name = state.get("driver_name")
        if driver is None and driver_name:
            driver = self.db.scalar(
                select(Driver).where(
                    Driver.customer_id == customer_id,
                    Driver.driver_name == driver_name,
                )
            )
        if driver is None:
            driver = self._latest_active_driver(customer_id)
        if driver is None:
            driver = self._latest_driver_record(customer_id)
        if driver is None:
            driver = Driver(customer_id=customer_id)
            self.db.add(driver)
            self.db.flush()

        # 创建或更新 Vehicle
        if vehicle is None:
            vehicle = Vehicle(driver_id=driver.id, status="available")
            self.db.add(vehicle)
            self.db.flush()

        state["_vehicle_id"] = vehicle.id
        if batch_item_index:
            vehicle_id_by_batch_item[str(batch_item_index)] = vehicle.id
            state["_vehicle_id_by_batch_item"] = vehicle_id_by_batch_item
        state["_vehicle_ids"] = list(dict.fromkeys([*(state.get("_vehicle_ids") or []), vehicle.id]))
        session.state = dict(state)

        self._fill_vehicle(vehicle, state)
        self._sync_customer_from_state(customer_id, "driver", state)
        self.sync_session_follow_ups(session, state)
        self.db.flush()
        MatchingService(self.db).match_vehicle(vehicle.id, commit=False)
        self._sync_match_missing_notice_follow_ups_for_vehicle(vehicle)
        self.db.commit()

    def _apply_update(
        self, customer_id: int, last_message_id: int | None, parsed: dict[str, Any]
    ) -> bool:
        session = self._session_for_update(customer_id, parsed or {})
        if session is None:
            return False
        parsed = dict(parsed or {})
        MessageClassifier._drop_location_references(parsed)
        if self._protect_confirmed_match_update(
            customer_id,
            session,
            parsed,
            last_message_id,
        ):
            self.db.commit()
            return True
        previous_state = dict(session.state or {})
        state = {**previous_state, **parsed}
        if last_message_id:
            updated_by_message_ids = list(state.get("_updated_by_message_ids") or [])
            updated_by_message_ids.append(last_message_id)
            state["_updated_by_message_ids"] = list(dict.fromkeys(updated_by_message_ids))
        cleared_location_addresses = self._clear_stale_location_addresses(
            state,
            previous_state,
            parsed,
        )
        session.state = state
        session.status = self._next_session_status(session.session_type, state)
        session.last_message_id = last_message_id
        if session.session_type == "cargo":
            cargo = self._cargo_for_session_update(customer_id, state)
            if cargo:
                self._clear_cargo_location_addresses(cargo, cleared_location_addresses)
                self._fill_cargo(cargo, state)
                state["_cargo_id"] = cargo.id
                state["_cargo_ids"] = list(
                    dict.fromkeys([*(state.get("_cargo_ids") or []), cargo.id])
                )
                session.state = dict(state)
                self._sync_customer_from_state(customer_id, "cargo_owner", state)
                self.db.flush()
                MatchingService(self.db).match_cargo(cargo.id, commit=False)
                self._sync_match_missing_notice_follow_ups_for_cargo(cargo)
        elif session.session_type == "driver":
            vehicle = self._vehicle_for_session_update(customer_id, state)
            if vehicle:
                self._clear_vehicle_location_addresses(vehicle, cleared_location_addresses)
                self._fill_vehicle(vehicle, state)
                if vehicle.driver:
                    self._fill_driver(vehicle.driver, state)
                state["_vehicle_id"] = vehicle.id
                state["_vehicle_ids"] = list(
                    dict.fromkeys([*(state.get("_vehicle_ids") or []), vehicle.id])
                )
                session.state = dict(state)
                self._sync_customer_from_state(customer_id, "driver", state)
                self.db.flush()
                MatchingService(self.db).match_vehicle(vehicle.id, commit=False)
                self._sync_match_missing_notice_follow_ups_for_vehicle(vehicle)
        self.sync_session_follow_ups(session, state)
        self.db.commit()
        return True

    def _protect_confirmed_match_update(
        self,
        customer_id: int,
        session: BusinessSession,
        parsed: dict[str, Any],
        last_message_id: int | None,
    ) -> bool:
        protected = self._confirmed_match_for_session_update(customer_id, session)
        if not protected:
            return False
        match, target = protected
        self._ensure_match_change_follow_up(
            customer_id,
            match.id,
            target,
            parsed,
            last_message_id,
        )
        self.db.flush()
        return True

    def _confirmed_match_for_session_update(
        self,
        customer_id: int,
        session: BusinessSession,
    ) -> tuple[MatchRecord, str] | None:
        state = dict(session.state or {})
        if session.session_type == "cargo":
            cargo = self._bound_cargo_from_state(customer_id, state)
            if not cargo:
                return None
            match = self.db.scalar(
                select(MatchRecord)
                .where(
                    MatchRecord.cargo_id == cargo.id,
                    MatchRecord.status == "confirmed",
                )
                .order_by(MatchRecord.updated_at.desc(), MatchRecord.id.desc())
            )
            if match:
                return match, "cargo"
        elif session.session_type == "driver":
            vehicle = self._bound_vehicle_from_state(customer_id, state)
            if not vehicle:
                return None
            match = self.db.scalar(
                select(MatchRecord)
                .where(
                    MatchRecord.vehicle_id == vehicle.id,
                    MatchRecord.status == "confirmed",
                )
                .order_by(MatchRecord.updated_at.desc(), MatchRecord.id.desc())
            )
            if match:
                return match, "driver"
        return None

    def _ensure_match_change_follow_up(
        self,
        customer_id: int,
        match_id: int,
        target: str,
        parsed: dict[str, Any],
        last_message_id: int | None,
    ) -> None:
        marker = f"match:{match_id}:{target}:change"
        existing = self.db.scalar(
            select(FollowUp)
            .where(
                FollowUp.customer_id == customer_id,
                FollowUp.follow_type == "match_change",
                self._content_contains_literal(marker),
            )
            .limit(1)
        )
        changed_fields = self._match_change_summary(parsed)
        content = (
            f"客户在已确认运输中反馈变更，请人工确认是否改派、调整地址/时间或重新通知双方。\n"
            f"变更内容：{changed_fields or '未识别到明确字段'}\n"
            f"消息ID：{last_message_id or '-'}\n"
            f"{marker}"
        )
        if existing:
            existing.status = "open"
            existing.title = f"运输变更待处理：匹配#{match_id}"
            existing.content = content
            existing.due_at = datetime.now(UTC).replace(tzinfo=None)
            existing.completed_at = None
            return
        self.db.add(
            FollowUp(
                customer_id=customer_id,
                status="open",
                follow_type="match_change",
                title=f"运输变更待处理：匹配#{match_id}",
                content=content,
                due_at=datetime.now(UTC).replace(tzinfo=None),
            )
        )

    @staticmethod
    def _match_change_summary(parsed: dict[str, Any]) -> str:
        labels = {
            "from_city": "装货城市",
            "from_address": "装货地址",
            "to_city": "卸货城市",
            "to_address": "卸货地址",
            "current_city": "当前位置",
            "current_address": "当前位置地址",
            "target_city": "目的城市",
            "target_address": "目的地址",
            "load_time": "装货时间",
            "available_time": "可用时间",
            "goods_name": "货物",
            "weight_ton": "重量",
            "truck_length": "车长",
            "truck_type": "车型",
        }
        parts = []
        for key, label in labels.items():
            value = parsed.get(key)
            if value in (None, ""):
                continue
            parts.append(f"{label}={value}")
        return "，".join(parts)

    def _session_for_update(
        self,
        customer_id: int,
        parsed: dict[str, Any],
    ) -> BusinessSession | None:
        batch_item_index = parsed.get("_batch_item_index")
        if batch_item_index:
            session = self.db.scalar(
                select(BusinessSession)
                .where(
                    BusinessSession.customer_id == customer_id,
                    BusinessSession.status.in_(["collecting", "ready"]),
                    func.json_extract(BusinessSession.state, "$._batch_item_index")
                    == batch_item_index,
                )
                .order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
            )
            if session:
                return session
        return self._latest_session(customer_id)

    @staticmethod
    def _clear_stale_location_addresses(
        state: dict[str, Any],
        previous_state: dict[str, Any],
        parsed: dict[str, Any],
    ) -> set[str]:
        cleared: set[str] = set()
        for city_key, address_key in (
            ("from_city", "from_address"),
            ("to_city", "to_address"),
        ):
            incoming_city = parsed.get(city_key)
            previous_city = previous_state.get(city_key)
            if incoming_city in (None, "") or previous_city in (None, ""):
                continue
            if not BusinessSessionService._field_conflicts(previous_city, incoming_city):
                continue
            incoming_address = parsed.get(address_key)
            previous_address = previous_state.get(address_key)
            if address_key in parsed and not BusinessSessionService._same_field_value(
                incoming_address,
                previous_address,
            ):
                continue
            state.pop(address_key, None)
            cleared.add(address_key)
        return cleared

    @staticmethod
    def _clear_cargo_location_addresses(cargo: Cargo, fields: set[str]) -> None:
        if "from_address" in fields:
            cargo.from_address = None
        if "to_address" in fields:
            cargo.to_address = None

    @staticmethod
    def _clear_vehicle_location_addresses(vehicle: Vehicle, fields: set[str]) -> None:
        if "from_address" in fields:
            vehicle.current_address = None
        if "to_address" in fields:
            vehicle.target_address = None

    def _sync_match_missing_notice_follow_ups_for_cargo(self, cargo: Cargo) -> int:
        completion = session_completion(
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
        if not completion.get("is_complete"):
            return 0
        matches = self.db.scalars(
            select(MatchRecord).where(
                MatchRecord.cargo_id == cargo.id,
                MatchRecord.status.in_(["recommended", "confirmed"]),
            )
        ).all()
        closed = 0
        for match in matches:
            closed += self._close_match_missing_notice_follow_ups(
                cargo.customer_id,
                match.id,
                "cargo",
            )
        return closed

    def _sync_match_missing_notice_follow_ups_for_vehicle(self, vehicle: Vehicle) -> int:
        completion = session_completion(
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
        if not completion.get("is_complete") or not vehicle.driver:
            return 0
        matches = self.db.scalars(
            select(MatchRecord).where(
                MatchRecord.vehicle_id == vehicle.id,
                MatchRecord.status.in_(["recommended", "confirmed"]),
            )
        ).all()
        closed = 0
        for match in matches:
            closed += self._close_match_missing_notice_follow_ups(
                vehicle.driver.customer_id,
                match.id,
                "driver",
            )
        return closed

    def _close_match_missing_notice_follow_ups(
        self,
        customer_id: int | None,
        match_id: int,
        target: str,
    ) -> int:
        if not customer_id:
            return 0
        notice_marker = f"match:{match_id}:{target}:notice_blocked"
        reply_marker = f"match:{match_id}:{target}:missing_reply_draft"
        follow_ups = self.db.scalars(
            select(FollowUp).where(
                FollowUp.customer_id == customer_id,
                FollowUp.status == "open",
                or_(
                    (
                        (FollowUp.follow_type == "notice_blocked")
                        & self._content_contains_literal(notice_marker)
                    ),
                    (
                        (FollowUp.follow_type == "auto_reply")
                        & self._content_contains_literal(reply_marker)
                    ),
                ),
            )
        ).all()
        completed_at = datetime.now(UTC).replace(tzinfo=None)
        for follow_up in follow_ups:
            follow_up.status = "done"
            follow_up.completed_at = completed_at
            if follow_up.follow_type == "auto_reply":
                follow_up.content = (
                    f"{follow_up.content or ''}\n匹配资料已补齐，自动关闭。"
                ).strip()
        return len(follow_ups)

    def _cargo_for_session_update(
        self,
        customer_id: int,
        state: dict[str, Any],
    ) -> Cargo | None:
        cargo = self._bound_cargo_from_state(customer_id, state)
        if cargo:
            return cargo
        cargo = self._find_matching_cargo(customer_id, state)
        if cargo:
            return cargo
        return self._latest_cargo(customer_id)

    def _vehicle_for_session_update(
        self,
        customer_id: int,
        state: dict[str, Any],
    ) -> Vehicle | None:
        vehicle = self._bound_vehicle_from_state(customer_id, state)
        if vehicle:
            return vehicle
        vehicle = self._find_matching_vehicle(customer_id, state)
        if vehicle:
            return vehicle
        return self._latest_vehicle(customer_id)

    def _bound_cargo_from_state(self, customer_id: int, state: dict[str, Any]) -> Cargo | None:
        for cargo_id in self._bound_entity_ids(state, "_cargo_id", "_cargo_id_by_batch_item"):
            cargo = self.db.get(Cargo, cargo_id)
            if not cargo or cargo.customer_id != customer_id:
                continue
            if cargo.status in {"cancelled", "closed", "completed"}:
                continue
            return cargo
        return None

    def _bound_vehicle_from_state(self, customer_id: int, state: dict[str, Any]) -> Vehicle | None:
        for vehicle_id in self._bound_entity_ids(state, "_vehicle_id", "_vehicle_id_by_batch_item"):
            vehicle = self.db.get(Vehicle, vehicle_id)
            if not vehicle or not vehicle.driver or vehicle.driver.customer_id != customer_id:
                continue
            return vehicle
        return None

    @staticmethod
    def _bound_entity_ids(
        state: dict[str, Any],
        direct_key: str,
        batch_map_key: str,
    ) -> list[int]:
        raw_ids: list[Any] = []
        batch_item_index = state.get("_batch_item_index")
        batch_map = state.get(batch_map_key)
        if batch_item_index and isinstance(batch_map, dict):
            raw_ids.append(batch_map.get(str(batch_item_index)))
        raw_ids.append(state.get(direct_key))
        ids: list[int] = []
        seen: set[int] = set()
        for raw_id in raw_ids:
            try:
                entity_id = int(raw_id)
            except (TypeError, ValueError):
                continue
            if entity_id in seen:
                continue
            seen.add(entity_id)
            ids.append(entity_id)
        return ids

    def _get_or_create_session(
        self,
        customer_id: int,
        last_message_id: int | None,
        session_type: str,
        parsed: dict[str, Any] | None = None,
    ) -> BusinessSession:
        parsed = parsed or {}
        batch_item_index = parsed.get("_batch_item_index")
        if batch_item_index:
            sessions = self.db.scalars(
                select(BusinessSession)
                .where(
                    BusinessSession.customer_id == customer_id,
                    BusinessSession.session_type == session_type,
                    BusinessSession.status.in_(["collecting", "ready"]),
                )
                .order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
            ).all()
            for session in sessions:
                state = session.state or {}
                if (
                    state.get("_generated_by_message_id") == last_message_id
                    and str(state.get("_batch_item_index") or "")
                    == str(batch_item_index)
                ):
                    return session
            session = BusinessSession(
                customer_id=customer_id,
                session_type=session_type,
                status="collecting",
                state={},
                last_message_id=last_message_id,
            )
            self.db.add(session)
            self.db.flush()
            return session

        session = self.db.scalar(
            select(BusinessSession)
            .where(
                BusinessSession.customer_id == customer_id,
                BusinessSession.session_type == session_type,
                BusinessSession.status.in_(["collecting", "ready"]),
            )
            .order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
        )
        if session and not self._should_start_new_session(session, parsed):
            return session
        session = BusinessSession(
            customer_id=customer_id,
            session_type=session_type,
            status="collecting",
            state={},
            last_message_id=last_message_id,
        )
        self.db.add(session)
        self.db.flush()
        return session

    def _latest_session(self, customer_id: int) -> BusinessSession | None:
        return self.db.scalar(
            select(BusinessSession)
            .where(
                BusinessSession.customer_id == customer_id,
                BusinessSession.status.in_(["collecting", "ready"]),
            )
            .order_by(BusinessSession.updated_at.desc())
        )

    @staticmethod
    def _next_session_status(session_type: str, state: dict[str, Any]) -> str:
        return "ready" if session_completion(session_type, state)["is_complete"] else "collecting"

    def _should_start_new_session(
        self,
        session: BusinessSession,
        parsed: dict[str, Any],
    ) -> bool:
        if not parsed or session.status == "closed":
            return False
        state = session.state or {}
        if not state:
            return False
        if not self._looks_like_new_business_record(parsed):
            return False
        conflicts = [
            field
            for field in self._session_identity_fields(session.session_type)
            if self._field_conflicts(state.get(field), parsed.get(field))
        ]
        if len(conflicts) >= 2:
            return True
        if "goods_name" in conflicts and any(
            parsed.get(field) for field in ("from_address", "from_city", "to_city", "weight_ton")
        ):
            return True
        if "from_address" in conflicts and any(
            parsed.get(field) for field in ("goods_name", "weight_ton", "truck_type", "phone")
        ):
            return True
        if "plate_number" in conflicts:
            return True
        return False

    @staticmethod
    def _looks_like_new_business_record(parsed: dict[str, Any]) -> bool:
        identity_fields = (
            "from_city",
            "from_address",
            "to_city",
            "to_address",
            "goods_name",
            "weight_ton",
            "volume_cbm",
            "truck_type",
            "truck_length",
            "plate_number",
        )
        return sum(1 for field in identity_fields if parsed.get(field) not in (None, "")) >= 3

    @staticmethod
    def _session_identity_fields(session_type: str) -> tuple[str, ...]:
        if session_type == "driver":
            return (
                "from_city",
                "from_address",
                "to_city",
                "to_address",
                "truck_type",
                "truck_length",
                "plate_number",
                "phone",
            )
        return (
            "from_city",
            "from_address",
            "to_city",
            "to_address",
            "goods_name",
            "weight_ton",
            "volume_cbm",
        )

    @staticmethod
    def _field_conflicts(existing: Any, incoming: Any) -> bool:
        if existing in (None, "") or incoming in (None, ""):
            return False
        try:
            return round(float(existing), 2) != round(float(incoming), 2)
        except (TypeError, ValueError):
            return str(existing).strip() != str(incoming).strip()

    @staticmethod
    def _same_field_value(left: Any, right: Any) -> bool:
        if left in (None, "") and right in (None, ""):
            return True
        if left in (None, "") or right in (None, ""):
            return False
        try:
            return round(float(left), 2) == round(float(right), 2)
        except (TypeError, ValueError):
            return str(left).strip() == str(right).strip()

    def _business_record_matches_state(
        self,
        record: dict[str, Any],
        state: dict[str, Any],
    ) -> bool:
        matched = 0
        for field, existing in record.items():
            incoming = state.get(field)
            if incoming in (None, "") or existing in (None, ""):
                continue
            if self._field_conflicts(existing, incoming):
                return False
            matched += 1
        return matched >= 2

    def _latest_cargo(
        self,
        customer_id: int,
        for_session: BusinessSession | None = None,
    ) -> Cargo | None:
        if for_session and for_session.state:
            existing = self._find_matching_cargo(customer_id, for_session.state)
            return existing
        return self.db.scalar(
            select(Cargo)
            .where(Cargo.customer_id == customer_id)
            .order_by(Cargo.updated_at.desc(), Cargo.id.desc())
        )

    def _latest_driver(
        self,
        customer_id: int,
        for_session: BusinessSession | None = None,
    ) -> Driver | None:
        if for_session and for_session.state:
            existing = self._find_matching_driver(customer_id, for_session.state)
            if existing:
                return existing
            return self._latest_active_driver(customer_id)
        return self._latest_active_driver(customer_id)

    def _latest_active_driver(self, customer_id: int) -> Driver | None:
        return self.db.scalar(
            select(Driver)
            .join(Vehicle)
            .where(
                Driver.customer_id == customer_id,
                Vehicle.status.in_(["available", "offline"]),
            )
            .order_by(Vehicle.updated_at.desc(), Driver.updated_at.desc(), Driver.id.desc())
        )

    def _latest_driver_record(self, customer_id: int) -> Driver | None:
        return self.db.scalar(
            select(Driver)
            .where(Driver.customer_id == customer_id)
            .order_by(Driver.updated_at.desc(), Driver.id.desc())
        )

    def _find_matching_cargo(self, customer_id: int, state: dict[str, Any]) -> Cargo | None:
        cargo_items = self.db.scalars(
            select(Cargo)
            .where(
                Cargo.customer_id == customer_id,
                Cargo.status.in_(["collecting", "pending_match"]),
            )
            .order_by(Cargo.updated_at.desc(), Cargo.id.desc())
        ).all()
        for cargo in cargo_items:
            if self._business_record_matches_state(
                {
                    "from_city": cargo.from_city,
                    "to_city": cargo.to_city,
                    "goods_name": cargo.goods_name,
                    "weight_ton": cargo.weight_ton,
                    "from_address": cargo.from_address,
                    "to_address": cargo.to_address,
                },
                state,
            ):
                return cargo
        return None

    def _find_matching_driver(self, customer_id: int, state: dict[str, Any]) -> Driver | None:
        """根据状态查找匹配的司机（已废弃，改为 _find_matching_vehicle）"""
        # 保留此方法用于兼容，新代码应使用 _find_matching_vehicle
        return None

    def _latest_vehicle(
        self,
        customer_id: int,
        for_session: BusinessSession | None = None,
    ) -> Vehicle | None:
        """获取客户最新的车辆"""
        if for_session and for_session.state:
            existing = self._find_matching_vehicle(customer_id, for_session.state)
            if existing:
                return existing
            return self._latest_active_vehicle(customer_id)
        return self._latest_active_vehicle(customer_id)

    def _latest_active_vehicle(self, customer_id: int) -> Vehicle | None:
        """获取客户最新的可用车辆"""
        return self.db.scalar(
            select(Vehicle)
            .join(Driver)
            .where(
                Driver.customer_id == customer_id,
                Vehicle.status.in_(["available", "offline"]),
            )
            .order_by(Vehicle.updated_at.desc(), Vehicle.id.desc())
        )

    def _find_matching_vehicle(self, customer_id: int, state: dict[str, Any]) -> Vehicle | None:
        """根据状态信息匹配车辆"""
        vehicles = self.db.scalars(
            select(Vehicle)
            .join(Driver)
            .where(
                Driver.customer_id == customer_id,
                Vehicle.status.in_(["available", "offline"]),
            )
            .order_by(Vehicle.updated_at.desc(), Vehicle.id.desc())
        ).all()
        for vehicle in vehicles:
            if self._business_record_matches_state(
                {
                    "from_city": vehicle.current_city,
                    "to_city": vehicle.target_city,
                    "truck_type": vehicle.truck_type,
                    "capacity_ton": vehicle.capacity_ton,
                    "plate_number": vehicle.plate_number,
                },
                state,
            ):
                return vehicle
        return None


    def _sync_customer_from_state(
        self, customer_id: int, customer_type: str, state: dict[str, Any]
    ) -> None:
        from app.models import Customer

        customer = self.db.get(Customer, customer_id)
        if not customer:
            return
        customer.customer_type = self._merge_customer_type(customer.customer_type, customer_type)
        if state.get("phone") and not customer.phone:
            customer.phone = state["phone"]
        self._append_common_route(customer, customer_type, state)

    @staticmethod
    def _merge_customer_type(current_type: str | None, incoming_type: str) -> str:
        current_type = current_type or "unknown"
        if current_type == "unknown":
            return incoming_type
        if current_type == incoming_type or current_type == "both":
            return current_type
        if {current_type, incoming_type} == {"cargo_owner", "driver"}:
            return "both"
        return current_type

    @staticmethod
    def _append_common_route(customer: Any, customer_type: str, state: dict[str, Any]) -> None:
        from_city = state.get("from_city")
        to_city = state.get("to_city")
        if not from_city or not to_city:
            return
        routes = list(customer.common_routes or [])
        route = {
            "type": "driver" if customer_type == "driver" else "cargo",
            "from_city": from_city,
            "to_city": to_city,
        }
        if any(
            item.get("type") == route["type"]
            and item.get("from_city") == route["from_city"]
            and item.get("to_city") == route["to_city"]
            for item in routes
        ):
            return
        routes.append(route)
        customer.common_routes = routes[-10:]

    @staticmethod
    def _parse_date(value: Any) -> datetime | None:
        if not value:
            return None
        if isinstance(value, datetime):
            return value.replace(tzinfo=None) if value.tzinfo else value
        try:
            return datetime.fromisoformat(str(value))
        except ValueError:
            return None

    def _fill_cargo(self, cargo: Cargo, state: dict[str, Any]) -> None:
        mapping = {
            "from_city": "from_city",
            "from_address": "from_address",
            "to_city": "to_city",
            "to_address": "to_address",
            "goods_name": "goods_name",
            "weight_ton": "weight_ton",
            "volume_cbm": "volume_cbm",
            "truck_type": "truck_type_required",
            "truck_type_required": "truck_type_required",
            "truck_length": "truck_length_required",
            "truck_length_required": "truck_length_required",
        }
        for source, target in mapping.items():
            if state.get(source) is not None:
                value = state[source]
                if source in NUMERIC_STATE_FIELDS:
                    value = _coerce_positive_number(value)
                    if value is None:
                        continue
                if source in ADDRESS_STATE_FIELDS and isinstance(value, str):
                    value = MessageClassifier._clean_address(value)
                    if not value:
                        continue
                setattr(cargo, target, value)
        if date := self._parse_date(state.get("date") or state.get("load_time")):
            cargo.load_time = date
        if (
            cargo.status == "collecting"
            and cargo.from_city
            and cargo.to_city
            and (cargo.goods_name or cargo.weight_ton)
        ):
            cargo.status = "pending_match"

    def _fill_driver(self, driver: Driver, state: dict[str, Any]) -> None:
        mapping = {
            "driver_name": "driver_name",
            "phone": "phone",
        }
        for source, target in mapping.items():
            if state.get(source) is not None:
                setattr(driver, target, state[source])

    def _fill_vehicle(self, vehicle: Vehicle, state: dict[str, Any]) -> None:
        """填充车辆信息（从状态中）"""
        mapping = {
            "from_city": "current_city",
            "current_city": "current_city",
            "from_address": "current_address",
            "current_address": "current_address",
            "to_city": "target_city",
            "target_city": "target_city",
            "to_address": "target_address",
            "target_address": "target_address",
            "truck_type": "truck_type",
            "truck_length": "truck_length",
            "weight_ton": "capacity_ton",
            "capacity_ton": "capacity_ton",
            "plate_number": "plate_number",
            "status": "status",
        }
        for source, target in mapping.items():
            if state.get(source) is not None:
                value = state[source]
                if source in NUMERIC_STATE_FIELDS:
                    value = _coerce_positive_number(value)
                    if value is None:
                        continue
                if source in ADDRESS_STATE_FIELDS and isinstance(value, str):
                    value = MessageClassifier._clean_address(value)
                    if not value:
                        continue
                setattr(vehicle, target, value)
        if date := self._parse_date(state.get("date") or state.get("available_time")):
            vehicle.available_time = date

    def _ensure_ready_follow_up(
        self,
        session: BusinessSession,
        previous_status: str | None,
        state: dict[str, Any],
    ) -> None:
        if session.status != "ready" or previous_status == "ready":
            return
        self.ensure_ready_follow_up(session, state)

    def ensure_ready_follow_up(
        self,
        session: BusinessSession,
        state: dict[str, Any] | None = None,
    ) -> bool:
        if session.status != "ready":
            return False
        existing = self.db.scalar(
            select(FollowUp).where(
                FollowUp.customer_id == session.customer_id,
                FollowUp.follow_type == "session_ready",
                FollowUp.content == f"business_session:{session.id}",
            )
        )
        if existing:
            return False

        state = state or session.state or {}
        title = self._ready_follow_up_title(session.session_type, state)
        follow_up = FollowUp(
            customer_id=session.customer_id,
            status="open",
            follow_type="session_ready",
            title=title,
            content=f"business_session:{session.id}",
        )
        self.db.add(follow_up)
        return True

    def sync_session_follow_ups(
        self,
        session: BusinessSession,
        state: dict[str, Any] | None = None,
    ) -> dict[str, bool]:
        state = state or session.state or {}
        if session.status == "collecting":
            created_missing = self.ensure_missing_follow_up(session, state)
            self._close_session_ready_follow_ups(session)
            return {"missing": created_missing, "ready": False}
        closed_missing = self._close_session_missing_follow_ups(session)
        ready_created = self.ensure_ready_follow_up(session, state)
        return {"missing_closed": closed_missing, "ready": ready_created}

    def ensure_missing_follow_up(
        self,
        session: BusinessSession,
        state: dict[str, Any] | None = None,
    ) -> bool:
        if session.status != "collecting":
            return False
        state = state or session.state or {}
        completion = session_completion(session.session_type, state)
        missing_fields = completion.get("missing_fields") or []
        suggested_reply = completion.get("suggested_reply")
        if not missing_fields or not suggested_reply:
            return False

        marker = self._session_missing_marker(session.id)
        dedupe_marker = self._session_missing_dedupe_marker(session.session_type, state, missing_fields)
        title = self._missing_follow_up_title(session.session_type, state, missing_fields)
        content = f"{suggested_reply}\n缺失字段：{'、'.join(missing_fields)}\n{marker}\n{dedupe_marker}"
        due_at = datetime.now(UTC).replace(tzinfo=None)
        self._close_duplicate_missing_follow_ups(session, dedupe_marker)
        self._sync_session_auto_reply_draft(session, suggested_reply, missing_fields, due_at)
        existing = self.db.scalar(
            select(FollowUp)
            .where(
                FollowUp.customer_id == session.customer_id,
                FollowUp.follow_type == "session_missing",
                self._content_contains_literal(marker),
            )
            .order_by(FollowUp.id.desc())
            .limit(1)
        )
        if existing:
            existing.status = "open"
            existing.title = title
            existing.content = content
            existing.due_at = due_at
            existing.completed_at = None
            return False
        self.db.add(
            FollowUp(
                customer_id=session.customer_id,
                status="open",
                follow_type="session_missing",
                title=title,
                content=content,
                due_at=due_at,
            )
        )
        return True

    def _sync_session_auto_reply_draft(
        self,
        session: BusinessSession,
        suggested_reply: str,
        missing_fields: list[str],
        due_at: datetime,
    ) -> None:
        marker = self._session_missing_auto_reply_marker(session.id)
        follow_ups = self.db.scalars(
            select(FollowUp)
            .where(
                FollowUp.customer_id == session.customer_id,
                FollowUp.status == "open",
                FollowUp.follow_type == "auto_reply",
                self._content_contains_literal(marker),
            )
            .order_by(FollowUp.id.asc())
        ).all()
        if not follow_ups:
            return
        customer = self.db.get(Customer, session.customer_id)
        draft_title = f"自动追问草稿：{customer.name or customer.id}" if customer else "自动追问草稿"
        draft_content = (
            f"建议发送：{suggested_reply}\n"
            f"缺失字段：{'、'.join(missing_fields)}\n"
            f"{marker}"
        )
        if len(follow_ups) > 1:
            self._merge_overlapping_auto_reply_follow_ups(follow_ups, due_at)
            return
        for follow_up in follow_ups:
            body = follow_up.content or ""
            if self._auto_reply_follow_up_has_multiple_session_markers(body, marker):
                self._sync_grouped_auto_reply_draft(follow_up, due_at)
                continue
            if "建议人工发送：" in body:
                follow_up.content = self._replace_auto_reply_advice(
                    body,
                    suggested_reply,
                    missing_fields,
                )
            elif "建议发送：" in body:
                follow_up.title = draft_title
                follow_up.content = draft_content
            else:
                continue
            follow_up.status = "open"
            follow_up.due_at = due_at
            follow_up.completed_at = None

    def _merge_overlapping_auto_reply_follow_ups(
        self,
        follow_ups: list[FollowUp],
        due_at: datetime,
        *,
        excluded_session_ids: set[int] | None = None,
    ) -> FollowUp | None:
        if not follow_ups:
            return None
        keeper = follow_ups[-1]
        all_session_ids: list[int] = []
        seen: set[int] = set()
        for follow_up in follow_ups:
            for session_id in self._auto_reply_marker_session_ids(follow_up.content or ""):
                if session_id in seen:
                    continue
                seen.add(session_id)
                all_session_ids.append(session_id)
        self._rewrite_auto_reply_follow_up_for_sessions(
            keeper,
            all_session_ids,
            due_at,
            excluded_session_ids=excluded_session_ids,
        )
        completed_at = datetime.now(UTC).replace(tzinfo=None)
        for follow_up in follow_ups:
            if follow_up.id == keeper.id:
                continue
            follow_up.status = "done"
            follow_up.completed_at = completed_at
            follow_up.content = (
                f"{follow_up.content or ''}\n已合并到新的自动追问待办 #{keeper.id}。"
            ).strip()
        return keeper

    def _sync_grouped_auto_reply_draft(
        self,
        follow_up: FollowUp,
        due_at: datetime,
        *,
        excluded_session_ids: set[int] | None = None,
    ) -> bool:
        content = follow_up.content or ""
        session_ids = self._auto_reply_marker_session_ids(content)
        if len(session_ids) <= 1:
            return False
        return self._rewrite_auto_reply_follow_up_for_sessions(
            follow_up,
            session_ids,
            due_at,
            excluded_session_ids=excluded_session_ids,
        )

    def _rewrite_auto_reply_follow_up_for_sessions(
        self,
        follow_up: FollowUp,
        session_ids: list[int],
        due_at: datetime,
        *,
        excluded_session_ids: set[int] | None = None,
    ) -> bool:
        content = follow_up.content or ""
        active_items: list[tuple[BusinessSession, str, list[str]]] = []
        excluded_session_ids = excluded_session_ids or set()
        for session_id in session_ids:
            if session_id in excluded_session_ids:
                continue
            session = self.db.get(BusinessSession, session_id)
            if not session or session.customer_id != follow_up.customer_id:
                continue
            if session.status != "collecting":
                continue
            completion = session_completion(session.session_type, session.state or {})
            suggested_reply = completion.get("suggested_reply")
            missing_fields = completion.get("missing_fields") or []
            if not suggested_reply or not missing_fields:
                continue
            active_items.append((session, suggested_reply, missing_fields))
        active_items.sort(key=lambda item: item[0].id)

        if not active_items:
            follow_up.status = "done"
            follow_up.completed_at = datetime.now(UTC).replace(tzinfo=None)
            follow_up.content = (
                f"{content}\n相关会话资料已补齐，自动关闭。"
            ).strip()
            return True

        if len(active_items) == 1:
            advice = active_items[0][1]
        else:
            lines = [
                f"{index}. {self._auto_reply_fragment(suggested_reply)}"
                for index, (_, suggested_reply, _) in enumerate(active_items, 1)
            ]
            advice = "这几条信息还差点资料，麻烦补充一下：\n" + "\n".join(lines)

        missing_text = self._grouped_auto_reply_missing_fields_text(active_items)
        marker_block = "\n".join(
            self._session_missing_auto_reply_marker(session.id)
            for session, _, _ in active_items
        )
        follow_up.content = self._replace_auto_reply_advice(
            content,
            advice,
            [missing_text],
        )
        follow_up.content = self._replace_auto_reply_marker_block(follow_up.content, marker_block)
        follow_up.status = "open"
        follow_up.due_at = due_at
        follow_up.completed_at = None
        return True

    @staticmethod
    def _auto_reply_follow_up_has_multiple_session_markers(content: str, marker: str) -> bool:
        session_ids = {
            session_id
            for line in [*(content or "").splitlines(), marker]
            if (session_id := BusinessSessionService._auto_reply_marker_session_id(line))
            is not None
        }
        return len(session_ids) > 1

    @staticmethod
    def _auto_reply_marker_session_ids(content: str) -> list[int]:
        ids: list[int] = []
        seen: set[int] = set()
        for line in (content or "").splitlines():
            session_id = BusinessSessionService._auto_reply_marker_session_id(line)
            if session_id is None or session_id in seen:
                continue
            seen.add(session_id)
            ids.append(session_id)
        return ids

    @staticmethod
    def _auto_reply_marker_session_id(value: str) -> int | None:
        text = (value or "").strip()
        prefix = "business_session:"
        if not text.startswith(prefix) or ":auto_reply_draft" not in text:
            return None
        raw_session_id = text.removeprefix(prefix).split(":", 1)[0]
        try:
            return int(raw_session_id)
        except ValueError:
            return None

    @staticmethod
    def _auto_reply_fragment(content: str) -> str:
        text = (content or "").strip()
        prompt_marker = "，麻烦补充一下："
        if prompt_marker in text:
            summary, _, questions = text.partition(prompt_marker)
            questions = questions.strip()
            return f"{summary}：{questions}" if questions else summary
        for suffix in ("，麻烦补充一下。", "麻烦补充一下。"):
            if text.endswith(suffix):
                return text[: -len(suffix)].rstrip("，,。 ")
        return text.rstrip("。")

    @staticmethod
    def _grouped_auto_reply_missing_fields_text(
        items: list[tuple[BusinessSession, str, list[str]]],
    ) -> str:
        if len(items) == 1:
            return "、".join(items[0][2])
        return "；".join(
            f"线路{index}: {'、'.join(missing_fields)}"
            for index, (_, _, missing_fields) in enumerate(items, 1)
        )

    @staticmethod
    def _replace_auto_reply_advice(
        content: str,
        suggested_reply: str,
        missing_fields: list[str],
    ) -> str:
        lines = []
        advice_prefix = "建议人工发送："
        replaced_advice = False
        replaced_missing = False
        skipping_old_advice = False
        for raw_line in (content or "").splitlines():
            text = raw_line.strip()
            if text.startswith("建议人工发送：") or text.startswith("建议发送："):
                prefix = "建议人工发送：" if text.startswith("建议人工发送：") else "建议发送："
                if not replaced_advice:
                    advice_prefix = prefix
                lines.append(f"{prefix}{suggested_reply}")
                replaced_advice = True
                skipping_old_advice = True
                continue
            if skipping_old_advice:
                if text.startswith("缺失字段："):
                    lines.append(f"缺失字段：{'、'.join(missing_fields)}")
                    replaced_missing = True
                    skipping_old_advice = False
                    continue
                if BusinessSessionService._is_auto_reply_marker_line(text):
                    if not replaced_missing:
                        lines.append(f"缺失字段：{'、'.join(missing_fields)}")
                        replaced_missing = True
                    lines.append(raw_line)
                    skipping_old_advice = False
                    continue
                continue
            if text.startswith("缺失字段："):
                lines.append(f"缺失字段：{'、'.join(missing_fields)}")
                replaced_missing = True
                continue
            lines.append(raw_line)
        if not replaced_advice:
            lines.append(f"{advice_prefix}{suggested_reply}")
        if not replaced_missing:
            insert_at = next(
                (
                    index + 1
                    for index, line in enumerate(lines)
                    if str(line).strip().startswith(("建议人工发送：", "建议发送："))
                ),
                len(lines),
            )
            lines.insert(insert_at, f"缺失字段：{'、'.join(missing_fields)}")
        return "\n".join(lines).strip()

    @staticmethod
    def _is_auto_reply_marker_line(value: str) -> bool:
        text = (value or "").strip()
        return (
            BusinessSessionService._auto_reply_marker_session_id(text) is not None
            or text.startswith("auto_reply:")
            or (text.startswith("customer:") and ":auto_reply:" in text)
        )

    @staticmethod
    def _replace_auto_reply_marker_block(content: str, marker_block: str) -> str:
        lines = [
            raw_line
            for raw_line in (content or "").splitlines()
            if not BusinessSessionService._is_auto_reply_marker_line(raw_line)
        ]
        if marker_block:
            lines.extend(marker_block.splitlines())
        return "\n".join(lines).strip()

    def commit_session(self, session: BusinessSession) -> dict[str, int | str | bool]:
        if session.status != "ready":
            raise ValueError("Only ready sessions can be committed")
        state = session.state or {}
        if session.session_type == "driver":
            vehicle = self._latest_vehicle(session.customer_id, for_session=session)

            # 创建或查询 Driver
            driver_name = state.get("driver_name")
            driver = self.db.scalar(
                select(Driver).where(
                    Driver.customer_id == session.customer_id,
                    Driver.driver_name == driver_name,
                )
            ) if driver_name else None
            if driver is None:
                driver = Driver(customer_id=session.customer_id)
                self.db.add(driver)
                self.db.flush()

            # 创建或更新 Vehicle
            created = vehicle is None
            if vehicle is None:
                vehicle = Vehicle(driver_id=driver.id, status="available")
                self.db.add(vehicle)
                self.db.flush()
                created = True
            self._fill_vehicle(vehicle, state)
            self._fill_driver(driver, state)
            self._sync_customer_from_state(session.customer_id, "driver", state)
            session.status = "closed"
            self._close_session_ready_follow_ups(session)
            self._close_session_missing_follow_ups(session)
            self.db.flush()
            match_result = MatchingService(self.db).match_vehicle(vehicle.id, commit=False)
            self.db.commit()
            return {
                "entity_type": "driver",
                "entity_id": driver.id,
                "created": created,
                "match_created": int(match_result.get("created") or 0),
                "match_updated": int(match_result.get("updated") or 0),
            }

        cargo = self._latest_cargo(session.customer_id, for_session=session)
        created = cargo is None
        if cargo is None or cargo.status not in {"collecting", "pending_match"}:
            cargo = Cargo(customer_id=session.customer_id, status="collecting")
            self.db.add(cargo)
            self.db.flush()
            created = True
        self._fill_cargo(cargo, state)
        self._sync_customer_from_state(session.customer_id, "cargo_owner", state)
        session.status = "closed"
        self._close_session_ready_follow_ups(session)
        self._close_session_missing_follow_ups(session)
        self.db.flush()
        match_result = MatchingService(self.db).match_cargo(cargo.id, commit=False)
        self.db.commit()
        return {
            "entity_type": "cargo",
            "entity_id": cargo.id,
            "created": created,
            "match_created": int(match_result.get("created") or 0),
            "match_updated": int(match_result.get("updated") or 0),
        }

    def _close_session_ready_follow_ups(self, session: BusinessSession) -> None:
        completed_at = datetime.now(UTC).replace(tzinfo=None)
        follow_ups = self.db.scalars(
            select(FollowUp).where(
                FollowUp.customer_id == session.customer_id,
                FollowUp.status == "open",
                FollowUp.follow_type == "session_ready",
                FollowUp.content == f"business_session:{session.id}",
            )
        ).all()
        for follow_up in follow_ups:
            follow_up.status = "done"
            follow_up.completed_at = completed_at

    def _close_session_missing_follow_ups(self, session: BusinessSession) -> bool:
        completed_at = datetime.now(UTC).replace(tzinfo=None)
        closed = False
        session_missing_follow_ups = self.db.scalars(
            select(FollowUp).where(
                FollowUp.customer_id == session.customer_id,
                FollowUp.status == "open",
                FollowUp.follow_type == "session_missing",
                self._content_contains_literal(self._session_missing_marker(session.id)),
            )
        ).all()
        for follow_up in session_missing_follow_ups:
            follow_up.status = "done"
            follow_up.completed_at = completed_at
            closed = True

        auto_reply_follow_ups = self.db.scalars(
            select(FollowUp).where(
                FollowUp.customer_id == session.customer_id,
                FollowUp.status == "open",
                FollowUp.follow_type == "auto_reply",
                self._content_contains_literal(
                    self._session_missing_auto_reply_marker(session.id)
                ),
            )
        ).all()
        if len(auto_reply_follow_ups) > 1:
            self._merge_overlapping_auto_reply_follow_ups(
                auto_reply_follow_ups,
                completed_at,
                excluded_session_ids={session.id},
            )
            return True
        for follow_up in auto_reply_follow_ups:
            if len(self._auto_reply_marker_session_ids(follow_up.content or "")) > 1:
                if self._sync_grouped_auto_reply_draft(follow_up, completed_at):
                    closed = True
                continue
            follow_up.status = "done"
            follow_up.completed_at = completed_at
            closed = True
        return closed

    @staticmethod
    def _ready_follow_up_title(session_type: str, state: dict[str, Any]) -> str:
        from_city = state.get("from_city") or "-"
        to_city = state.get("to_city") or "-"
        if session_type == "driver":
            vehicle = "".join(
                str(value)
                for value in [state.get("truck_length"), state.get("truck_type")]
                if value
            )
            return f"车源已收齐：{vehicle or '车辆'} {from_city}到{to_city}"
        goods = state.get("goods_name") or "货源"
        weight = f"{state.get('weight_ton')}吨" if state.get("weight_ton") else ""
        volume = f"{state.get('volume_cbm')}方" if state.get("volume_cbm") else ""
        return f"货源已收齐：{from_city}到{to_city} {goods}{weight or volume}"

    @staticmethod
    def _missing_follow_up_title(
        session_type: str,
        state: dict[str, Any],
        missing_fields: list[str],
    ) -> str:
        from_city = state.get("from_city") or "-"
        to_city = state.get("to_city") or "-"
        label = "车源" if session_type == "driver" else "货源"
        return f"补充{label}资料：{from_city}到{to_city} 缺{'、'.join(missing_fields[:3])}"

    @staticmethod
    def _session_missing_marker(session_id: int) -> str:
        return f"business_session:{session_id}:missing"

    @staticmethod
    def _session_missing_dedupe_marker(
        session_type: str,
        state: dict[str, Any],
        missing_fields: list[str],
    ) -> str:
        keys = [
            "from_city",
            "to_city",
            "from_address",
            "to_address",
            "goods_name",
            "weight_ton",
            "volume_cbm",
            "phone",
            "truck_length",
            "truck_type",
        ]
        payload = {
            "type": session_type,
            "missing": sorted(str(item) for item in missing_fields),
            "state": {key: state.get(key) for key in keys if state.get(key) is not None},
        }
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return f"business_session_missing_dedupe:{raw}"

    def _close_duplicate_missing_follow_ups(
        self, session: BusinessSession, dedupe_marker: str
    ) -> None:
        duplicates = self.db.scalars(
            select(FollowUp).where(
                FollowUp.customer_id == session.customer_id,
                FollowUp.status == "open",
                FollowUp.follow_type == "session_missing",
                self._content_contains_literal(dedupe_marker),
                ~self._content_contains_literal(self._session_missing_marker(session.id)),
            )
        ).all()
        completed_at = datetime.now(UTC).replace(tzinfo=None)
        for follow_up in duplicates:
            follow_up.status = "done"
            follow_up.completed_at = completed_at

    @staticmethod
    def _session_missing_auto_reply_marker(session_id: int) -> str:
        return f"business_session:{session_id}:auto_reply_draft"

    @staticmethod
    def _content_contains_literal(value: str):
        escaped = (
            value.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        return FollowUp.content.like(f"%{escaped}%", escape="\\")
