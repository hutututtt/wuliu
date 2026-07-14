import asyncio
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, object_session

from app.core.config import settings
from app.models import BusinessSession, Customer, FollowUp, Message
from app.services.auto_reply_runtime import (
    acquire_auto_reply_send_locks,
    auto_reply_env_value as _auto_reply_env_value,
    auto_reply_lock_key,
    minute_in_service_window as _minute_in_service_window,
    parse_env_assignment as _parse_env_assignment,
    parse_env_assignment_value as _parse_env_assignment_value,
    parse_service_window as _parse_service_window,
    release_auto_reply_send_locks,
)
from app.services.business_session_service import BusinessSessionService
from app.services.session_completion import session_completion
from app.services.wecom_client import WeComClient
from app.services.wecom_errors import friendly_wecom_error

SCAN_AUTO_REPLY_QUIET_SECONDS = 30


@dataclass(frozen=True)
class MissingReplyCandidate:
    session: BusinessSession
    content: str
    missing_fields: list[str]
    marker: str
    content_marker: str
    legacy_marker: str
    session_marker: str
    legacy_session_marker: str

    @property
    def markers(self) -> list[str]:
        return [
            self.marker,
            self.content_marker,
            self.legacy_marker,
            self.session_marker,
            self.legacy_session_marker,
        ]

    @property
    def dedupe_markers(self) -> list[str]:
        return [self.marker, self.content_marker, self.legacy_marker, self.session_marker]

    @property
    def scoped_markers(self) -> list[str]:
        if self.is_generic:
            return [self.marker, self.session_marker, self.legacy_session_marker]
        return self.markers

    @property
    def scoped_dedupe_markers(self) -> list[str]:
        if self.is_generic:
            return [self.marker, self.session_marker, self.legacy_session_marker]
        return self.dedupe_markers

    @property
    def is_generic(self) -> bool:
        state = self.session.state or {}
        identity_keys = (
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
            "current_city",
            "current_address",
            "target_city",
            "target_address",
        )
        return not any(bool(state.get(key)) for key in identity_keys)


def auto_reply_lock_markers_for_candidate(candidate: MissingReplyCandidate) -> list[str]:
    return [candidate.legacy_session_marker, candidate.session_marker]


def auto_reply_missing_session_enabled() -> bool:
    env_value = _auto_reply_env_value("AUTO_REPLY_MISSING_SESSION")
    if env_value is not None:
        return env_value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(settings.auto_reply_missing_session)


def _auto_reply_service_window_setting() -> str:
    env_value = _auto_reply_env_value("AUTO_REPLY_SERVICE_WINDOW")
    if env_value is not None:
        return env_value
    return settings.auto_reply_service_window


def _auto_reply_service_timezone_setting() -> str:
    env_value = _auto_reply_env_value("AUTO_REPLY_SERVICE_TIMEZONE")
    if env_value is not None:
        return env_value or "Asia/Shanghai"
    return settings.auto_reply_service_timezone or "Asia/Shanghai"


class AutoReplyService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def send_missing_session_reply(
        self,
        customer_id: int,
        *,
        session_type: str | None = None,
        last_message_id: int | None = None,
        respect_quiet_period: bool = False,
    ) -> dict[str, Any]:
        if not auto_reply_missing_session_enabled():
            return {"status": "disabled", "customer_id": customer_id}
        session = self._latest_collecting_session(
            customer_id,
            session_type=session_type,
            last_message_id=last_message_id,
        )
        if not session:
            return {"status": "no_collecting_session", "customer_id": customer_id}
        return self._send_missing_session_reply_for_session(
            session,
            respect_quiet_period=respect_quiet_period,
        )

    def send_missing_session_replies_for_message(
        self,
        customer_id: int,
        *,
        last_message_id: int | None,
        session_type: str | None = None,
    ) -> dict[str, Any]:
        if not auto_reply_missing_session_enabled():
            return {"status": "disabled", "customer_id": customer_id}
        if last_message_id is None:
            return self.send_missing_session_reply(
                customer_id,
                session_type=session_type,
                respect_quiet_period=True,
            )
        sessions = self._collecting_sessions_for_message(
            customer_id,
            last_message_id=last_message_id,
            session_type=session_type,
        )
        if not sessions:
            return {"status": "no_collecting_session", "customer_id": customer_id}
        quiet_until = self._recent_customer_message_quiet_until(customer_id)
        if quiet_until:
            results = [
                {
                    "status": "waiting_recent_message",
                    "customer_id": session.customer_id,
                    "session_id": session.id,
                    "quiet_until": quiet_until.isoformat(),
                }
                for session in sessions
            ]
            return {
                "status": "waiting_recent_message",
                "customer_id": customer_id,
                "grouped": len(sessions) > 1,
                "session_count": len(sessions),
                "summary": {"waiting_recent_message": len(sessions)},
                "messages_sent": 0,
                "results": results,
            }
        service_window_until = self._auto_reply_service_window_wait_until()
        if service_window_until:
            results = [
                {
                    "status": "waiting_service_window",
                    "customer_id": session.customer_id,
                    "session_id": session.id,
                    "resume_at": service_window_until.isoformat(),
                }
                for session in sessions
            ]
            return {
                "status": "waiting_service_window",
                "customer_id": customer_id,
                "grouped": len(sessions) > 1,
                "session_count": len(sessions),
                "summary": {"waiting_service_window": len(sessions)},
                "messages_sent": 0,
                "results": results,
            }
        if len(sessions) == 1:
            return self._send_missing_session_reply_for_session(sessions[0])
        results = self._send_missing_session_replies_for_customer(sessions)
        summary: dict[str, int] = {}
        for item in results:
            status = str(item.get("status") or "unknown")
            summary[status] = summary.get(status, 0) + 1
        sent_message_ids = {
            item.get("message_id")
            for item in results
            if item.get("status") == "sent" and item.get("message_id") is not None
        }
        return {
            "status": "sent" if sent_message_ids else "grouped",
            "customer_id": customer_id,
            "grouped": True,
            "session_count": len(sessions),
            "summary": summary,
            "messages_sent": len(sent_message_ids),
            "results": results,
        }

    def scan_missing_session_replies(self, limit: int = 100) -> dict[str, Any]:
        if not auto_reply_missing_session_enabled():
            return {"status": "disabled", "scanned": 0, "results": []}
        sessions = self.db.scalars(
            select(BusinessSession)
            .where(BusinessSession.status == "collecting")
            .order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
            .limit(limit)
        ).all()
        sessions_by_customer: dict[int, list[BusinessSession]] = {}
        for session in sessions:
            sessions_by_customer.setdefault(session.customer_id, []).append(session)
        results = [
            item
            for customer_sessions in sessions_by_customer.values()
            for item in self._send_missing_session_replies_for_customer(
                customer_sessions,
                respect_quiet_period=True,
            )
        ]
        summary: dict[str, int] = {}
        for item in results:
            status = str(item.get("status") or "unknown")
            summary[status] = summary.get(status, 0) + 1
        sent_message_ids = {
            item.get("message_id")
            for item in results
            if item.get("status") == "sent" and item.get("message_id") is not None
        }
        return {
            "status": "scanned",
            "scanned": len(sessions),
            "summary": summary,
            "messages_sent": len(sent_message_ids),
            "results": results,
        }

    def _send_missing_session_replies_for_customer(
        self,
        sessions: list[BusinessSession],
        *,
        respect_quiet_period: bool = False,
    ) -> list[dict[str, Any]]:
        if not sessions:
            return []
        if len(sessions) == 1:
            return [
                self._send_missing_session_reply_for_session(
                    sessions[0],
                    respect_quiet_period=respect_quiet_period,
                )
            ]

        customer_id = sessions[0].customer_id
        result_by_session_id: dict[int, dict[str, Any]] = {}
        if respect_quiet_period:
            quiet_until = self._recent_customer_message_quiet_until(customer_id)
            if quiet_until:
                for session in sessions:
                    result_by_session_id[session.id] = {
                        "status": "waiting_recent_message",
                        "customer_id": session.customer_id,
                        "session_id": session.id,
                        "quiet_until": quiet_until.isoformat(),
                    }
                return [result_by_session_id[session.id] for session in sessions]
        service_window_until = self._auto_reply_service_window_wait_until()
        if service_window_until:
            for session in sessions:
                result_by_session_id[session.id] = {
                    "status": "waiting_service_window",
                    "customer_id": session.customer_id,
                    "session_id": session.id,
                    "resume_at": service_window_until.isoformat(),
                }
            return [result_by_session_id[session.id] for session in sessions]

        candidates: list[MissingReplyCandidate] = []
        for session in sessions:
            candidate, terminal_result = self._prepare_missing_reply_candidate(session)
            if terminal_result is not None:
                result_by_session_id[session.id] = terminal_result
                continue
            assert candidate is not None
            if self._has_recent_same_auto_reply(
                customer_id,
                candidate.content,
                candidate=candidate,
            ):
                self._record_duplicate_auto_reply_skip(
                    customer_id,
                    candidate.session.id,
                    candidate.content,
                    candidate.marker,
                    candidate.session_marker,
                )
                result_by_session_id[candidate.session.id] = {
                    "status": "duplicate",
                    "customer_id": customer_id,
                    "session_id": candidate.session.id,
                    "grouped": len(sessions) > 1,
                }
                continue
            candidates.append(candidate)

        if not candidates:
            if result_by_session_id:
                self.db.commit()
            return [result_by_session_id[session.id] for session in sessions]

        content = self._combined_missing_reply_content(candidates)
        grouped = len(candidates) > 1
        single_candidate = candidates[0] if len(candidates) == 1 else None
        if self._has_recent_same_auto_reply(customer_id, content, candidate=single_candidate):
            for candidate in candidates:
                self._record_duplicate_auto_reply_skip(
                    customer_id,
                    candidate.session.id,
                    content,
                    candidate.marker,
                    candidate.session_marker,
                )
                result_by_session_id[candidate.session.id] = {
                    "status": "duplicate",
                    "customer_id": customer_id,
                    "session_id": candidate.session.id,
                    "grouped": grouped,
                }
            self.db.commit()
            return [result_by_session_id[session.id] for session in sessions]

        customer = self.db.get(Customer, customer_id)
        if not customer:
            if result_by_session_id:
                self.db.commit()
            for candidate in candidates:
                result_by_session_id[candidate.session.id] = {
                    "status": "missing_customer",
                    "customer_id": customer_id,
                    "session_id": candidate.session.id,
                }
            return [result_by_session_id[session.id] for session in sessions]

        if result_by_session_id:
            self.db.commit()
        locked, lock_keys = acquire_auto_reply_send_locks(
            self.db,
            customer_id=customer.id,
            markers=[
                marker
                for candidate in candidates
                for marker in auto_reply_lock_markers_for_candidate(candidate)
            ],
        )
        if not locked:
            for candidate in candidates:
                result_by_session_id[candidate.session.id] = {
                    "status": "sending",
                    "customer_id": customer_id,
                    "session_id": candidate.session.id,
                    "grouped": grouped,
                }
            return [result_by_session_id[session.id] for session in sessions]

        message, error = self._send_text(customer, content)
        if error:
            follow_ups_by_session_id = self._ensure_failed_auto_reply_follow_ups(
                customer,
                candidates,
                content,
                error,
            )
            release_auto_reply_send_locks(self.db, lock_keys)
            self.db.commit()
            for candidate in candidates:
                follow_up = follow_ups_by_session_id[candidate.session.id]
                result_by_session_id[candidate.session.id] = {
                    "status": "failed",
                    "customer_id": customer_id,
                    "session_id": candidate.session.id,
                    "follow_up_id": follow_up.id,
                    "error": error,
                    "grouped": grouped,
                }
            return [result_by_session_id[session.id] for session in sessions]

        assert message is not None
        all_markers = [marker for candidate in candidates for marker in candidate.scoped_markers]
        closed_follow_ups = self._close_open_auto_reply_follow_ups(
            customer.id,
            all_markers,
            sent_session_ids={candidate.session.id for candidate in candidates},
        )
        marker_block = self._candidate_marker_block(candidates)
        self._record_auto_reply_follow_up(customer, content, candidates[0].marker, marker_block)
        release_auto_reply_send_locks(self.db, lock_keys)
        self.db.commit()
        for candidate in candidates:
            result_by_session_id[candidate.session.id] = {
                "status": "sent",
                "customer_id": customer_id,
                "session_id": candidate.session.id,
                "message_id": message.id,
                "closed_follow_ups": closed_follow_ups,
                "grouped": grouped,
            }
        return [result_by_session_id[session.id] for session in sessions]

    def _send_missing_session_reply_for_session(
        self,
        session: BusinessSession,
        *,
        respect_quiet_period: bool = False,
    ) -> dict[str, Any]:
        if respect_quiet_period:
            quiet_until = self._recent_customer_message_quiet_until(session.customer_id)
            if quiet_until:
                return {
                    "status": "waiting_recent_message",
                    "customer_id": session.customer_id,
                    "session_id": session.id,
                    "quiet_until": quiet_until.isoformat(),
                }
        service_window_until = self._auto_reply_service_window_wait_until()
        if service_window_until:
            return {
                "status": "waiting_service_window",
                "customer_id": session.customer_id,
                "session_id": session.id,
                "resume_at": service_window_until.isoformat(),
            }
        candidate, terminal_result = self._prepare_missing_reply_candidate(session)
        if terminal_result is not None:
            if terminal_result.get("status") in {"complete", "staff_replied"}:
                self.db.commit()
            return terminal_result
        assert candidate is not None
        if self._has_recent_same_auto_reply(
            session.customer_id,
            candidate.content,
            candidate=candidate,
        ):
            self._record_duplicate_auto_reply_skip(
                session.customer_id,
                session.id,
                candidate.content,
                candidate.marker,
                candidate.session_marker,
            )
            self.db.commit()
            return {
                "status": "duplicate",
                "customer_id": session.customer_id,
                "session_id": session.id,
            }
        customer = self.db.get(Customer, session.customer_id)
        if not customer:
            return {"status": "missing_customer", "customer_id": session.customer_id}
        locked, lock_keys = acquire_auto_reply_send_locks(
            self.db,
            customer_id=customer.id,
            markers=auto_reply_lock_markers_for_candidate(candidate),
        )
        if not locked:
            return {
                "status": "sending",
                "customer_id": session.customer_id,
                "session_id": session.id,
            }
        message, error = self._send_text(customer, candidate.content)
        if error:
            follow_up = self._ensure_auto_reply_follow_up(
                customer,
                candidate.content,
                candidate.marker,
                candidate.session_marker,
                error,
                lookup_markers=candidate.scoped_markers,
            )
            release_auto_reply_send_locks(self.db, lock_keys)
            self.db.commit()
            return {
                "status": "failed",
                "customer_id": session.customer_id,
                "session_id": session.id,
                "follow_up_id": follow_up.id,
                "error": error,
            }
        assert message is not None
        closed_follow_ups = self._close_open_auto_reply_follow_ups(
            customer.id,
            candidate.scoped_markers,
            sent_session_ids={candidate.session.id},
        )
        self._record_auto_reply_follow_up(
            customer,
            candidate.content,
            candidate.marker,
            candidate.session_marker,
        )
        release_auto_reply_send_locks(self.db, lock_keys)
        self.db.commit()
        return {
            "status": "sent",
            "customer_id": session.customer_id,
            "session_id": session.id,
            "message_id": message.id,
            "closed_follow_ups": closed_follow_ups,
        }

    def _prepare_missing_reply_candidate(
        self,
        session: BusinessSession,
    ) -> tuple[MissingReplyCandidate | None, dict[str, Any] | None]:
        completion = session_completion(session.session_type, session.state or {})
        content = completion.get("suggested_reply")
        missing_fields = completion.get("missing_fields") or []
        if not content or not missing_fields:
            follow_up_sync = self._sync_complete_session_follow_ups(session)
            return None, {
                "status": "complete",
                "customer_id": session.customer_id,
                "session_id": session.id,
                **follow_up_sync,
            }
        candidate = self._candidate_from_session(session, content, missing_fields)
        if self._has_staff_reply_after_auto_reply(
            candidate
        ) or self._has_manual_staff_missing_reply(candidate):
            self._record_staff_replied_auto_reply_skip(candidate)
            return None, {
                "status": "staff_replied",
                "customer_id": session.customer_id,
                "session_id": session.id,
            }
        if self._has_sent_auto_reply_for_candidate(candidate):
            return None, {
                "status": "duplicate",
                "customer_id": session.customer_id,
                "session_id": session.id,
            }
        return candidate, None

    @classmethod
    def _candidate_from_session(
        cls,
        session: BusinessSession,
        content: str,
        missing_fields: list[str],
    ) -> MissingReplyCandidate:
        return MissingReplyCandidate(
            session=session,
            content=content,
            missing_fields=missing_fields,
            marker=cls._auto_reply_marker(session.id, missing_fields),
            content_marker=cls._content_auto_reply_marker(
                session.customer_id,
                missing_fields,
                content,
            ),
            legacy_marker=cls._legacy_auto_reply_marker(
                session.customer_id,
                missing_fields,
                content,
            ),
            session_marker=cls._session_missing_auto_reply_marker(session.id, missing_fields),
            legacy_session_marker=cls._legacy_session_missing_auto_reply_marker(session.id),
        )

    @classmethod
    def _combined_missing_reply_content(cls, candidates: list[MissingReplyCandidate]) -> str:
        if len(candidates) == 1:
            return candidates[0].content
        ordered_candidates = sorted(candidates, key=lambda candidate: candidate.session.id)
        lines = [
            f"{index}. {cls._auto_reply_fragment(candidate.content)}"
            for index, candidate in enumerate(ordered_candidates, 1)
        ]
        return "这几条信息还差点资料，麻烦补充一下：\n" + "\n".join(lines)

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
    def _candidate_marker_block(candidates: list[MissingReplyCandidate]) -> str:
        markers: list[str] = []
        seen: set[str] = set()
        for candidate in candidates:
            for marker in candidate.markers:
                if marker in seen:
                    continue
                seen.add(marker)
                markers.append(marker)
        return "\n".join(markers)

    def _ensure_failed_auto_reply_follow_ups(
        self,
        customer: Customer,
        candidates: list[MissingReplyCandidate],
        content: str,
        error: dict[str, str],
    ) -> dict[int, FollowUp]:
        if len(candidates) <= 1 or not any(candidate.is_generic for candidate in candidates):
            marker_block = self._candidate_marker_block(candidates)
            follow_up = self._ensure_auto_reply_follow_up(
                customer,
                content,
                candidates[0].marker,
                marker_block,
                error,
                lookup_markers=[
                    marker for candidate in candidates for marker in candidate.scoped_markers
                ],
            )
            return {candidate.session.id: follow_up for candidate in candidates}

        follow_ups_by_session_id: dict[int, FollowUp] = {}
        non_generic_candidates = [
            candidate for candidate in candidates if not candidate.is_generic
        ]
        if non_generic_candidates:
            marker_block = self._candidate_marker_block(non_generic_candidates)
            follow_up = self._ensure_auto_reply_follow_up(
                customer,
                self._combined_missing_reply_content(non_generic_candidates),
                non_generic_candidates[0].marker,
                marker_block,
                error,
                lookup_markers=[
                    marker
                    for candidate in non_generic_candidates
                    for marker in candidate.scoped_markers
                ],
            )
            for candidate in non_generic_candidates:
                follow_ups_by_session_id[candidate.session.id] = follow_up

        for candidate in candidates:
            if not candidate.is_generic:
                continue
            follow_ups_by_session_id[candidate.session.id] = self._ensure_auto_reply_follow_up(
                customer,
                candidate.content,
                candidate.marker,
                candidate.session_marker,
                error,
                lookup_markers=candidate.scoped_markers,
            )
        return follow_ups_by_session_id

    def _latest_collecting_session(
        self,
        customer_id: int,
        *,
        session_type: str | None = None,
        last_message_id: int | None = None,
    ) -> BusinessSession | None:
        stmt = select(BusinessSession).where(
            BusinessSession.customer_id == customer_id,
            BusinessSession.status == "collecting",
        )
        if session_type:
            stmt = stmt.where(BusinessSession.session_type == session_type)
        if last_message_id is not None:
            stmt = stmt.where(BusinessSession.last_message_id == last_message_id)
        return self.db.scalar(
            stmt.order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc()).limit(1)
        )

    def _collecting_sessions_for_message(
        self,
        customer_id: int,
        *,
        last_message_id: int,
        session_type: str | None = None,
    ) -> list[BusinessSession]:
        stmt = select(BusinessSession).where(
            BusinessSession.customer_id == customer_id,
            BusinessSession.status == "collecting",
            BusinessSession.last_message_id == last_message_id,
        )
        if session_type:
            stmt = stmt.where(BusinessSession.session_type == session_type)
        return list(
            self.db.scalars(
                stmt.order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
            ).all()
        )

    def _has_sent_auto_reply(self, customer_id: int, markers: list[str]) -> bool:
        markers = [marker for marker in markers if marker]
        if not markers:
            return False
        cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=24)
        return bool(
            self.db.scalar(
                select(FollowUp.id)
                .where(
                    FollowUp.customer_id == customer_id,
                    FollowUp.follow_type == "auto_reply",
                    FollowUp.status == "done",
                    FollowUp.title != "自动追问已跳过",
                    func.coalesce(
                        FollowUp.completed_at,
                        FollowUp.updated_at,
                        FollowUp.created_at,
                    )
                    >= cutoff,
                    or_(*[self._content_contains_marker(marker) for marker in markers]),
                )
                .limit(1)
            )
        )

    def _has_sent_auto_reply_for_candidate(self, candidate: MissingReplyCandidate) -> bool:
        if self._has_sent_auto_reply(candidate.session.customer_id, candidate.scoped_dedupe_markers):
            return True
        legacy_marker = candidate.legacy_session_marker
        if not legacy_marker:
            return False
        cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=24)
        follow_up = self.db.scalar(
            select(FollowUp)
            .where(
                FollowUp.customer_id == candidate.session.customer_id,
                FollowUp.follow_type == "auto_reply",
                FollowUp.status == "done",
                FollowUp.title != "自动追问已跳过",
                func.coalesce(
                    FollowUp.completed_at,
                    FollowUp.updated_at,
                    FollowUp.created_at,
                )
                >= cutoff,
                self._content_contains_marker(legacy_marker),
            )
            .order_by(FollowUp.id.desc())
            .limit(1)
        )
        if not follow_up:
            return False
        content = follow_up.content or ""
        return self._legacy_session_follow_up_matches_missing_fields(
            content,
            candidate.missing_fields,
        )

    def _has_staff_reply_after_auto_reply(self, candidate: MissingReplyCandidate) -> bool:
        session_marker_prefix = self._legacy_session_missing_auto_reply_marker(candidate.session.id)
        sent_follow_up = self.db.scalar(
            select(FollowUp)
            .where(
                FollowUp.customer_id == candidate.session.customer_id,
                FollowUp.follow_type == "auto_reply",
                FollowUp.status == "done",
                FollowUp.title == "自动追问已发送",
                self._content_contains_marker(session_marker_prefix),
            )
            .order_by(FollowUp.completed_at.desc(), FollowUp.id.desc())
            .limit(1)
        )
        if not sent_follow_up:
            return False
        sent_at = sent_follow_up.completed_at or sent_follow_up.updated_at or sent_follow_up.created_at
        if not sent_at:
            return False
        staff_messages = self.db.scalars(
            select(Message)
            .where(
                Message.customer_id == candidate.session.customer_id,
                Message.sender_type == "staff",
                or_(Message.classification.is_(None), Message.classification != "auto_reply"),
                Message.created_at > sent_at,
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
        ).all()
        for staff_message in staff_messages:
            if not staff_message.created_at:
                continue
            if self._has_newer_customer_message(candidate, staff_message.created_at):
                continue
            staff_text = staff_message.processed_content or staff_message.content or ""
            if self._staff_reply_matches_sent_auto_reply_takeover(
                staff_text,
                candidate,
                sent_follow_up.content or "",
            ):
                return True
        return False

    def _has_manual_staff_missing_reply(self, candidate: MissingReplyCandidate) -> bool:
        latest_customer_message = self._latest_customer_message_for_candidate(candidate)
        if not latest_customer_message or not latest_customer_message.created_at:
            return False
        staff_messages = self.db.scalars(
            select(Message)
            .where(
                Message.customer_id == candidate.session.customer_id,
                Message.sender_type == "staff",
                or_(Message.classification.is_(None), Message.classification != "auto_reply"),
                Message.created_at > latest_customer_message.created_at,
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
        ).all()
        for staff_message in staff_messages:
            if self._has_newer_customer_message(
                candidate,
                staff_message.created_at,
            ):
                continue
            staff_text = staff_message.processed_content or staff_message.content or ""
            if self._manual_staff_reply_matches_candidate(staff_text, candidate):
                return True
        return False

    def _has_newer_customer_message(
        self,
        candidate: MissingReplyCandidate,
        since: datetime | None,
    ) -> bool:
        if since is None:
            return False
        if candidate.session.last_message_id:
            return bool(
                self.db.scalar(
                    select(Message.id)
                    .where(
                        Message.id == candidate.session.last_message_id,
                        Message.customer_id == candidate.session.customer_id,
                        Message.sender_type == "customer",
                        Message.created_at > since,
                    )
                    .limit(1)
                )
            )
        newer_messages = self.db.scalars(
            select(Message)
            .where(
                Message.customer_id == candidate.session.customer_id,
                Message.sender_type == "customer",
                Message.created_at > since,
            )
            .order_by(Message.created_at.asc(), Message.id.asc())
            .limit(20)
        ).all()
        if not newer_messages:
            return False
        if not self._manual_staff_reply_needs_session_identity(candidate):
            return True
        for message in newer_messages:
            if self._customer_message_can_update_candidate(message, candidate):
                return True
        return False

    @classmethod
    def _customer_message_can_update_candidate(
        cls,
        message: Message,
        candidate: MissingReplyCandidate,
    ) -> bool:
        compact_text = cls._compact_manual_reply_text(
            message.processed_content or message.content or ""
        )
        if not compact_text:
            return True
        if cls._customer_message_mentions_candidate_identity(compact_text, candidate):
            return True
        return not cls._message_mentions_any_collecting_session_identity(
            compact_text,
            candidate,
        )

    @classmethod
    def _customer_message_mentions_candidate_identity(
        cls,
        compact_text: str,
        candidate: MissingReplyCandidate,
    ) -> bool:
        state = candidate.session.state or {}
        origin = cls._first_compact_state_value(
            state,
            "from_city",
            "from_address",
            "current_city",
            "current_address",
        )
        destination = cls._first_compact_state_value(
            state,
            "to_city",
            "to_address",
            "target_city",
            "target_address",
        )
        if origin and destination and origin in compact_text and destination in compact_text:
            if cls._customer_has_duplicate_route_collecting_sessions(
                candidate,
                origin,
                destination,
            ):
                distinguishing_fragments = cls._session_distinguishing_fragments(state)
                if not distinguishing_fragments:
                    return True
                return any(fragment in compact_text for fragment in distinguishing_fragments)
            return True
        if cls._manual_staff_reply_mentions_unique_session_fragment(compact_text, candidate):
            return True
        plate = cls._first_compact_state_value(state, "plate_number")
        if plate and plate in compact_text:
            return True
        return any(
            fragment in compact_text
            for fragment in cls._session_distinguishing_fragments(state)
        )

    @classmethod
    def _message_mentions_any_collecting_session_identity(
        cls,
        compact_text: str,
        candidate: MissingReplyCandidate,
    ) -> bool:
        session_db = object_session(candidate.session)
        if session_db is None:
            return False
        sessions = session_db.scalars(
            select(BusinessSession).where(
                BusinessSession.customer_id == candidate.session.customer_id,
                BusinessSession.status == "collecting",
            )
        ).all()
        for session in sessions:
            for fragment in cls._session_identity_fragments(session.state or {}):
                if fragment in compact_text:
                    return True
        return False

    def _latest_customer_message_for_candidate(
        self,
        candidate: MissingReplyCandidate,
    ) -> Message | None:
        if candidate.session.last_message_id:
            message = self.db.get(Message, candidate.session.last_message_id)
            if message and message.sender_type == "customer" and message.created_at:
                return message
        if self._manual_staff_reply_needs_session_identity(candidate):
            messages = self.db.scalars(
                select(Message)
                .where(
                    Message.customer_id == candidate.session.customer_id,
                    Message.sender_type == "customer",
                )
                .order_by(Message.created_at.desc(), Message.id.desc())
                .limit(50)
            ).all()
            for message in messages:
                if self._customer_message_can_update_candidate(message, candidate):
                    return message
            return None
        return self.db.scalar(
            select(Message)
            .where(
                Message.customer_id == candidate.session.customer_id,
                Message.sender_type == "customer",
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
        )

    @classmethod
    def _manual_staff_reply_matches_candidate(
        cls,
        staff_text: str,
        candidate: MissingReplyCandidate,
    ) -> bool:
        compact_staff = cls._compact_manual_reply_text(staff_text)
        if not compact_staff:
            return False
        if cls._manual_staff_reply_needs_session_identity(candidate) and not cls._manual_staff_reply_mentions_session_identity(
            compact_staff,
            candidate,
        ):
            return False
        compact_fragment = cls._compact_manual_reply_text(
            cls._auto_reply_fragment(candidate.content)
        )
        if len(compact_fragment) >= 8 and compact_fragment in compact_staff:
            return True
        if len(compact_staff) >= 12 and compact_staff in compact_fragment:
            return True
        return cls._manual_staff_reply_covers_missing_fields(
            compact_staff,
            candidate.missing_fields,
            candidate,
        )

    @classmethod
    def _staff_reply_matches_sent_auto_reply_takeover(
        cls,
        staff_text: str,
        candidate: MissingReplyCandidate,
        sent_auto_reply_content: str = "",
    ) -> bool:
        compact_staff = cls._compact_manual_reply_text(staff_text)
        if not compact_staff:
            return False
        if cls._manual_staff_reply_needs_session_identity(candidate):
            if cls._sent_auto_reply_was_grouped_for_candidate(
                sent_auto_reply_content,
                candidate,
            ) and cls._staff_reply_mentions_grouped_takeover(compact_staff):
                return True
            return cls._manual_staff_reply_mentions_session_identity(
                compact_staff,
                candidate,
            )
        return True

    @classmethod
    def _sent_auto_reply_was_grouped_for_candidate(
        cls,
        sent_auto_reply_content: str,
        candidate: MissingReplyCandidate,
    ) -> bool:
        content = sent_auto_reply_content or ""
        if not cls._content_text_contains_marker(content, candidate.session_marker):
            return False
        if "这几条信息还差点资料" in content:
            return True
        marker_count = len(
            re.findall(r"business_session:\d+:auto_reply_draft", content)
        )
        return marker_count > 1

    @staticmethod
    def _staff_reply_mentions_grouped_takeover(compact_staff_text: str) -> bool:
        grouped_terms = (
            "这两票",
            "两票",
            "这几票",
            "几票",
            "这些",
            "这几条",
            "全部",
            "都",
            "一起",
            "一并",
            "这两辆",
            "两辆",
            "这几辆",
            "几辆",
            "这两台",
            "两台",
            "这几台",
            "几台",
            "这些车",
            "这几辆车",
            "这两辆车",
            "这几台车",
            "这两台车",
        )
        takeover_terms = ("人工", "确认", "跟", "问", "处理", "补", "缺", "资料")
        return any(term in compact_staff_text for term in grouped_terms) and any(
            term in compact_staff_text for term in takeover_terms
        )

    @staticmethod
    def _compact_manual_reply_text(text: str) -> str:
        return re.sub(r"[\s，。！？、,.!?；;：:（）()【】\[\]{}<>《》\"'“”‘’/\\\-]+", "", text or "")

    @classmethod
    def _manual_staff_reply_covers_missing_fields(
        cls,
        compact_staff_text: str,
        missing_fields: list[str],
        candidate: MissingReplyCandidate,
    ) -> bool:
        if not missing_fields:
            return False
        if cls._manual_staff_reply_needs_session_identity(
            candidate,
        ) and not cls._manual_staff_reply_mentions_session_identity(
            compact_staff_text,
            candidate,
        ):
            return False
        return all(
            cls._missing_field_mentioned(compact_staff_text, str(field))
            for field in missing_fields
        )

    @classmethod
    def _manual_staff_reply_needs_session_identity(
        cls,
        candidate: MissingReplyCandidate,
    ) -> bool:
        return (
            not candidate.is_generic
            and cls._customer_has_multiple_collecting_sessions(candidate)
        )

    @staticmethod
    def _customer_has_multiple_collecting_sessions(candidate: MissingReplyCandidate) -> bool:
        session_db = object_session(candidate.session)
        if session_db is None:
            return True
        return (
            session_db.scalar(
                select(func.count(BusinessSession.id)).where(
                    BusinessSession.customer_id == candidate.session.customer_id,
                    BusinessSession.status == "collecting",
                )
            )
            or 0
        ) > 1

    @classmethod
    def _manual_staff_reply_mentions_session_identity(
        cls,
        compact_staff_text: str,
        candidate: MissingReplyCandidate,
    ) -> bool:
        state = candidate.session.state or {}
        origin = cls._first_compact_state_value(
            state,
            "from_city",
            "from_address",
            "current_city",
            "current_address",
        )
        destination = cls._first_compact_state_value(
            state,
            "to_city",
            "to_address",
            "target_city",
            "target_address",
        )
        if origin and destination:
            origin_mentioned = origin in compact_staff_text
            destination_mentioned = destination in compact_staff_text
            if origin_mentioned and destination_mentioned:
                if cls._customer_has_duplicate_route_collecting_sessions(
                    candidate,
                    origin,
                    destination,
                ):
                    distinguishing_fragments = cls._session_distinguishing_fragments(state)
                    if not distinguishing_fragments:
                        return True
                    mentioned_distinguishing_fragments = [
                        fragment
                        for fragment in distinguishing_fragments
                        if fragment in compact_staff_text
                    ]
                    if not mentioned_distinguishing_fragments:
                        return False
                    return cls._has_longest_mentioned_identity_fragment(
                        compact_staff_text,
                        candidate,
                        mentioned_distinguishing_fragments,
                        distinguishing_only=True,
                    )
                return True
            return cls._manual_staff_reply_mentions_unique_session_fragment(
                compact_staff_text,
                candidate,
            )
        if cls._manual_staff_reply_mentions_unique_session_fragment(
            compact_staff_text,
            candidate,
        ):
            return True
        plate = cls._first_compact_state_value(state, "plate_number")
        if plate:
            return plate in compact_staff_text
        fragments = [
            item
            for item in (
                origin,
                destination,
                cls._compact_state_value(state, "goods_name", min_length=1),
                cls._first_compact_state_value(state, "truck_length"),
                cls._first_compact_state_value(state, "truck_type"),
            )
            if item
        ]
        if not fragments:
            return True
        return any(fragment in compact_staff_text for fragment in fragments)

    @classmethod
    def _manual_staff_reply_mentions_unique_session_fragment(
        cls,
        compact_staff_text: str,
        candidate: MissingReplyCandidate,
    ) -> bool:
        session_db = object_session(candidate.session)
        if session_db is None:
            return False
        candidate_fragments = cls._session_identity_fragments(candidate.session.state or {})
        mentioned_fragments = [
            fragment for fragment in candidate_fragments if fragment in compact_staff_text
        ]
        if not mentioned_fragments:
            return False
        return cls._has_longest_mentioned_identity_fragment(
            compact_staff_text,
            candidate,
            mentioned_fragments,
        )

    @classmethod
    def _has_longest_mentioned_identity_fragment(
        cls,
        compact_staff_text: str,
        candidate: MissingReplyCandidate,
        candidate_mentioned_fragments: list[str],
        *,
        distinguishing_only: bool = False,
    ) -> bool:
        session_db = object_session(candidate.session)
        if session_db is None:
            return False
        sessions = session_db.scalars(
            select(BusinessSession).where(
                BusinessSession.customer_id == candidate.session.customer_id,
                BusinessSession.status == "collecting",
            )
        ).all()
        all_mentioned_fragments: set[str] = set()
        for session in sessions:
            fragments = (
                cls._session_distinguishing_fragments(session.state or {})
                if distinguishing_only
                else cls._session_identity_fragments(session.state or {})
            )
            for fragment in fragments:
                if fragment in compact_staff_text:
                    all_mentioned_fragments.add(fragment)
        if not all_mentioned_fragments:
            return False
        longest_length = max(len(fragment) for fragment in all_mentioned_fragments)
        longest_candidate_fragments = {
            fragment
            for fragment in candidate_mentioned_fragments
            if len(fragment) == longest_length
        }
        if not longest_candidate_fragments:
            return False
        fragment_owner_count: dict[str, int] = {
            fragment: 0 for fragment in longest_candidate_fragments
        }
        for session in sessions:
            fragments = set(
                cls._session_distinguishing_fragments(session.state or {})
                if distinguishing_only
                else cls._session_identity_fragments(session.state or {})
            )
            for fragment in longest_candidate_fragments:
                if fragment in fragments:
                    fragment_owner_count[fragment] += 1
        return any(count == 1 for count in fragment_owner_count.values())

    @classmethod
    def _session_identity_fragments(cls, state: dict[str, Any]) -> list[str]:
        fragments: list[str] = []
        seen: set[str] = set()
        for key in (
            "from_city",
            "from_address",
            "current_city",
            "current_address",
            "to_city",
            "to_address",
            "target_city",
            "target_address",
            "goods_name",
            "plate_number",
            "truck_length",
            "truck_type",
        ):
            fragment = cls._compact_state_value(
                state,
                key,
                min_length=1 if key == "goods_name" else 2,
            )
            if not fragment or fragment in seen:
                continue
            seen.add(fragment)
            fragments.append(fragment)
        return fragments

    @classmethod
    def _compact_state_value(
        cls,
        state: dict[str, Any],
        key: str,
        *,
        min_length: int = 2,
    ) -> str | None:
        value = state.get(key)
        if value in (None, ""):
            return None
        text = cls._compact_manual_reply_text(str(value))
        if text and len(text) >= min_length:
            return text
        return None

    @classmethod
    def _customer_has_duplicate_route_collecting_sessions(
        cls,
        candidate: MissingReplyCandidate,
        origin: str,
        destination: str,
    ) -> bool:
        session_db = object_session(candidate.session)
        if session_db is None:
            return False
        sessions = session_db.scalars(
            select(BusinessSession).where(
                BusinessSession.customer_id == candidate.session.customer_id,
                BusinessSession.status == "collecting",
                BusinessSession.id != candidate.session.id,
            )
        ).all()
        for session in sessions:
            state = session.state or {}
            other_origin = cls._first_compact_state_value(
                state,
                "from_city",
                "from_address",
                "current_city",
                "current_address",
            )
            other_destination = cls._first_compact_state_value(
                state,
                "to_city",
                "to_address",
                "target_city",
                "target_address",
            )
            if origin == other_origin and destination == other_destination:
                return True
        return False

    @classmethod
    def _session_distinguishing_fragments(cls, state: dict[str, Any]) -> list[str]:
        fragments: list[str] = []
        seen: set[str] = set()
        for key in ("goods_name", "plate_number", "truck_length", "truck_type"):
            fragment = cls._compact_state_value(
                state,
                key,
                min_length=1 if key == "goods_name" else 2,
            )
            if not fragment or fragment in seen:
                continue
            seen.add(fragment)
            fragments.append(fragment)
        return fragments

    @classmethod
    def _first_compact_state_value(cls, state: dict[str, Any], *keys: str) -> str | None:
        for key in keys:
            text = cls._compact_state_value(state, key)
            if text:
                return text
        return None

    @staticmethod
    def _missing_field_mentioned(compact_staff_text: str, field: str) -> bool:
        keywords = {
            "装货地": ("装货地", "装货地址", "装车地", "发货地", "起点", "哪里装", "哪装"),
            "卸货地": ("卸货地", "卸货地址", "目的地", "终点", "哪里卸", "哪卸", "到哪里", "到哪"),
            "货物名称": ("货物名称", "货名", "品名", "什么货", "货物"),
            "重量/体积": ("重量", "吨", "体积", "方", "多少吨", "多少方"),
            "装货时间": (
                "装货时间",
                "装车时间",
                "装货日期",
                "装车日期",
                "装货几点",
                "装车几点",
                "几点装",
                "几点装货",
                "几点装车",
                "什么时候装",
                "什么时候装货",
                "什么时候装车",
                "哪天装",
                "哪天装货",
                "哪天装车",
                "几号装",
                "几号装货",
                "几号装车",
                "何时装",
            ),
            "当前位置": ("当前位置", "车在哪", "车在", "哪里", "哪儿", "哪边"),
            "去向": ("去向", "目的地", "去哪", "到哪", "到哪里", "终点"),
            "车长": ("车长", "几米", "多少米"),
            "车型": ("车型", "什么车", "车厢", "厢车", "高栏", "平板"),
            "可装时间": (
                "可装时间",
                "可装日期",
                "装车时间",
                "装货时间",
                "什么时候能装",
                "什么时候可装",
                "哪天能装",
                "哪天可装",
                "几点能装",
                "几点可装",
                "几号能装",
                "几号可装",
                "何时能装",
            ),
        }.get(field, (field,))
        compact_keywords = [
            AutoReplyService._compact_manual_reply_text(keyword)
            for keyword in keywords
        ]
        return any(keyword and keyword in compact_staff_text for keyword in compact_keywords)

    def _record_staff_replied_auto_reply_skip(self, candidate: MissingReplyCandidate) -> None:
        existing = self.db.scalar(
            select(FollowUp)
            .where(
                FollowUp.customer_id == candidate.session.customer_id,
                FollowUp.follow_type == "auto_reply",
                FollowUp.title == "自动追问已跳过",
                self._content_contains_marker(candidate.marker),
            )
            .order_by(FollowUp.id.desc())
            .limit(1)
        )
        if existing:
            return
        now = datetime.now(UTC).replace(tzinfo=None)
        self.db.add(
            FollowUp(
                customer_id=candidate.session.customer_id,
                status="done",
                follow_type="auto_reply",
                title="自动追问已跳过",
                content=(
                    "客服已人工回复或追问客户，本次不再自动发送，避免重复打扰。\n"
                    f"{self._marker_text(candidate.marker, candidate.session_marker)}"
                ),
                due_at=now,
                completed_at=now,
            )
        )
        self.db.flush()

    @staticmethod
    def _legacy_session_follow_up_matches_missing_fields(
        content: str,
        missing_fields: list[str],
    ) -> bool:
        if "auto_reply:" in content:
            return False
        expected = {str(field) for field in missing_fields}
        known_fields = {
            "装货地",
            "卸货地",
            "货物名称",
            "重量/体积",
            "装货时间",
            "当前位置",
            "去向",
            "车长",
            "车型",
            "可装时间",
        }
        found = {field for field in known_fields if field in content}
        if found:
            return found == expected
        return all(field in content for field in expected)

    def _sync_complete_session_follow_ups(self, session: BusinessSession) -> dict[str, Any]:
        if session.status == "collecting":
            session.status = "ready"
        result = BusinessSessionService(self.db).sync_session_follow_ups(
            session,
            session.state or {},
        )
        return {
            "session_status": session.status,
            "missing_follow_ups_closed": bool(result.get("missing_closed")),
            "ready_follow_up_created": bool(result.get("ready")),
        }

    def _close_open_auto_reply_follow_ups(
        self,
        customer_id: int,
        markers: list[str],
        *,
        sent_session_ids: set[int] | None = None,
    ) -> int:
        markers = [marker for marker in markers if marker]
        if not markers:
            return 0
        follow_ups = self.db.scalars(
            select(FollowUp)
            .where(
                FollowUp.customer_id == customer_id,
                FollowUp.follow_type == "auto_reply",
                FollowUp.status == "open",
                or_(*[self._content_contains_marker(marker) for marker in markers]),
            )
            .order_by(FollowUp.id.asc())
        ).all()
        completed_at = datetime.now(UTC).replace(tzinfo=None)
        closed = 0
        for follow_up in follow_ups:
            if sent_session_ids and self._refresh_grouped_follow_up_after_send(
                follow_up,
                sent_session_ids,
                completed_at,
            ):
                if follow_up.status != "open":
                    closed += 1
                continue
            follow_up.status = "done"
            follow_up.completed_at = completed_at
            follow_up.content = (
                f"{follow_up.content or ''}\n自动追问已重新发送，旧待办关闭。"
            ).strip()
            closed += 1
        return closed

    def _refresh_grouped_follow_up_after_send(
        self,
        follow_up: FollowUp,
        sent_session_ids: set[int],
        due_at: datetime,
    ) -> bool:
        session_ids = BusinessSessionService._auto_reply_marker_session_ids(
            follow_up.content or ""
        )
        if len(session_ids) <= 1:
            return False
        if not any(session_id in sent_session_ids for session_id in session_ids):
            return False
        if all(session_id in sent_session_ids for session_id in session_ids):
            return False
        return BusinessSessionService(self.db)._rewrite_auto_reply_follow_up_for_sessions(
            follow_up,
            session_ids,
            due_at,
            excluded_session_ids=sent_session_ids,
        )

    def _recent_customer_message_quiet_until(self, customer_id: int) -> datetime | None:
        latest_message = self.db.scalar(
            select(Message)
            .where(
                Message.customer_id == customer_id,
                Message.sender_type == "customer",
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
        )
        if not latest_message or not latest_message.created_at:
            return None
        now = datetime.now(UTC).replace(tzinfo=None)
        quiet_until = latest_message.created_at + timedelta(seconds=SCAN_AUTO_REPLY_QUIET_SECONDS)
        if quiet_until > now:
            return quiet_until
        return None

    def _auto_reply_service_window_wait_until(self) -> datetime | None:
        parsed = _parse_service_window(_auto_reply_service_window_setting())
        if parsed is None:
            return None
        try:
            tz = ZoneInfo(_auto_reply_service_timezone_setting())
        except ZoneInfoNotFoundError:
            tz = ZoneInfo("Asia/Shanghai")
        now = datetime.now(tz)
        start_minutes, end_minutes = parsed
        current_minutes = now.hour * 60 + now.minute
        if _minute_in_service_window(current_minutes, start_minutes, end_minutes):
            return None
        resume_date = now.date()
        if start_minutes <= end_minutes:
            if current_minutes >= end_minutes:
                resume_date = resume_date + timedelta(days=1)
        else:
            if current_minutes >= end_minutes and current_minutes < start_minutes:
                resume_date = resume_date
            else:
                resume_date = resume_date + timedelta(days=1)
        resume = datetime.combine(resume_date, datetime.min.time(), tzinfo=tz) + timedelta(
            minutes=start_minutes
        )
        return resume.astimezone(UTC).replace(tzinfo=None)

    def _has_recent_same_auto_reply(
        self,
        customer_id: int,
        content: str,
        *,
        candidate: MissingReplyCandidate | None = None,
    ) -> bool:
        if candidate is not None and candidate.is_generic:
            return False
        cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=24)
        content_variants = self._auto_reply_content_variants(content)
        return bool(
            self.db.scalar(
                select(Message.id)
                .where(
                    Message.customer_id == customer_id,
                    Message.sender_type == "staff",
                    Message.classification == "auto_reply",
                    Message.content.in_(content_variants),
                    Message.created_at >= cutoff,
                )
                .limit(1)
            )
        )

    @staticmethod
    def _is_generic_missing_reply_candidate(candidate: MissingReplyCandidate) -> bool:
        return candidate.is_generic

    def _send_text(
        self, customer: Customer, content: str
    ) -> tuple[Message | None, dict[str, str] | None]:
        if not customer.wecom_external_userid or customer.wecom_external_userid == "sys":
            return None, {"code": "missing_external_userid", "message": "客户缺企微客户ID"}
        if not customer.wecom_open_kfid:
            return None, {"code": "missing_open_kfid", "message": "客户缺客服账号"}
        try:
            result = asyncio.run(
                WeComClient().send_kf_text(
                    customer.wecom_open_kfid,
                    customer.wecom_external_userid,
                    content,
                )
            )
        except RuntimeError as exc:
            _, detail = friendly_wecom_error(str(exc))
            return None, detail
        except httpx.HTTPError:
            return None, {"code": "wecom_request_failed", "message": "企微请求失败"}

        message = Message(
            customer_id=customer.id,
            source="wecom_kf",
            external_msg_id=result.get("msgid"),
            sender_type="staff",
            msg_type="text",
            content=content,
            raw_payload=result,
            classification="auto_reply",
            parsed_result={},
        )
        self.db.add(message)
        self.db.flush()
        return message, None

    def _ensure_auto_reply_follow_up(
        self,
        customer: Customer,
        content: str,
        marker: str,
        session_marker: str | None,
        error: dict[str, str],
        lookup_markers: list[str] | None = None,
    ) -> FollowUp:
        markers = [item for item in (lookup_markers or [marker]) if item]
        existing = self.db.scalar(
            select(FollowUp)
            .where(
                FollowUp.customer_id == customer.id,
                FollowUp.follow_type == "auto_reply",
                FollowUp.status == "open",
                or_(*[self._content_contains_marker(item) for item in markers]),
            )
            .order_by(FollowUp.id.desc())
            .limit(1)
        )
        advice = (error.get("advice") or "").strip()
        marker_text = self._marker_text(marker, session_marker)
        body = (
            f"自动追问未发送：{error.get('message') or error.get('code')}\n"
            f"{f'处理建议：{advice}{chr(10)}' if advice else ''}"
            f"建议人工发送：{content}\n"
            f"{marker_text}"
        )
        if existing:
            existing.status = "open"
            existing.title = "自动追问待人工处理"
            existing.content = body
            existing.due_at = datetime.now(UTC).replace(tzinfo=None)
            existing.completed_at = None
            return existing
        follow_up = FollowUp(
            customer_id=customer.id,
            status="open",
            follow_type="auto_reply",
            title="自动追问待人工处理",
            content=body,
            due_at=datetime.now(UTC).replace(tzinfo=None),
        )
        self.db.add(follow_up)
        self.db.flush()
        return follow_up

    def _record_auto_reply_follow_up(
        self,
        customer: Customer,
        content: str,
        marker: str,
        session_marker: str | None = None,
    ) -> None:
        self.db.add(
            FollowUp(
                customer_id=customer.id,
                status="done",
                follow_type="auto_reply",
                title="自动追问已发送",
                content=(
                    f"已自动发送：{content}\n"
                    f"{self._marker_text(marker, session_marker)}"
                ),
                due_at=datetime.now(UTC).replace(tzinfo=None),
                completed_at=datetime.now(UTC).replace(tzinfo=None),
            )
        )

    def _record_duplicate_auto_reply_skip(
        self,
        customer_id: int,
        session_id: int,
        content: str,
        marker: str,
        session_marker: str,
    ) -> None:
        existing = self.db.scalar(
            select(FollowUp)
            .where(
                FollowUp.customer_id == customer_id,
                FollowUp.follow_type == "auto_reply",
                FollowUp.title == "自动追问已跳过",
                self._content_contains_marker(marker),
            )
            .order_by(FollowUp.id.desc())
            .limit(1)
        )
        if existing:
            return
        now = datetime.now(UTC).replace(tzinfo=None)
        self.db.add(
            FollowUp(
                customer_id=customer_id,
                status="done",
                follow_type="auto_reply",
                title="自动追问已跳过",
                content=(
                    f"24小时内已发送相同自动追问，本次跳过：{content}\n"
                    f"business_session:{session_id}:auto_reply_skipped\n"
                    f"{session_marker}\n{marker}"
                ),
                due_at=now,
                completed_at=now,
            )
        )

    @staticmethod
    def _auto_reply_marker(session_id: int | None, missing_fields: list[str]) -> str:
        payload = {
            "session_id": session_id,
            "missing_fields": [str(item) for item in missing_fields],
        }
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
        return f"auto_reply:{digest}"

    @staticmethod
    def _content_auto_reply_marker(
        customer_id: int | None, missing_fields: list[str], content: str
    ) -> str:
        payload = {
            "customer_id": customer_id,
            "missing_fields": [str(item) for item in missing_fields],
            "content": content,
        }
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
        return f"auto_reply:{digest}"

    @staticmethod
    def _legacy_auto_reply_marker(
        customer_id: int | None, missing_fields: list[str], content: str
    ) -> str:
        field_key = "-".join(str(item) for item in missing_fields)
        return f"customer:{customer_id}:auto_reply:{field_key}:{content}"

    @staticmethod
    def _content_contains_marker(marker: str):
        escaped = (
            marker.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        return FollowUp.content.like(f"%{escaped}%", escape="\\")

    @staticmethod
    def _content_text_contains_marker(content: str, marker: str) -> bool:
        return bool(marker) and marker in (content or "")

    @staticmethod
    def _marker_text(marker: str, extra_markers: str | None = None) -> str:
        markers: list[str] = []
        seen: set[str] = set()
        for item in [marker, *(extra_markers or "").splitlines()]:
            text = item.strip()
            if not text or text in seen:
                continue
            seen.add(text)
            markers.append(text)
        return "\n".join(markers)

    @classmethod
    def _auto_reply_content_variants(cls, content: str) -> list[str]:
        variants = [content]
        text = (content or "").strip()
        if "，麻烦补充一下：" in text:
            legacy_text = text.split("，麻烦补充一下：", 1)[0] + "，麻烦补充一下。"
            variants.append(legacy_text)
        prefix = "这几条信息还差点资料，麻烦补充一下：\n"
        if text.startswith(prefix):
            fragments = []
            legacy_fragments = []
            for line in text.removeprefix(prefix).splitlines():
                _, separator, fragment = line.partition(". ")
                if separator and fragment.strip():
                    clean_fragment = fragment.strip()
                    fragments.append(clean_fragment)
                    legacy_fragments.append(cls._legacy_auto_reply_fragment(clean_fragment))
            if fragments:
                variants.append(f"{'；'.join(fragments)}，麻烦补充一下。")
            legacy_fragments = [fragment for fragment in legacy_fragments if fragment]
            if legacy_fragments:
                variants.append(f"{'；'.join(legacy_fragments)}，麻烦补充一下。")
        return list(dict.fromkeys(variants))

    @staticmethod
    def _legacy_auto_reply_fragment(content: str) -> str:
        text = (content or "").strip()
        prompt_marker = "，麻烦补充一下："
        if prompt_marker in text:
            text = text.split(prompt_marker, 1)[0]
        elif "：" in text and "还差" in text:
            text = text.split("：", 1)[0]
        for suffix in ("，麻烦补充一下。", "麻烦补充一下。"):
            if text.endswith(suffix):
                text = text[: -len(suffix)]
        return text.rstrip("，,。 ")

    def send_ask_message(
        self,
        customer_id: int,
        ask_message: str,
    ) -> dict[str, Any]:
        """发送主动追问消息（字段缺失时调用）"""
        customer = self.db.get(Customer, customer_id)
        if not customer:
            return {"status": "missing_customer", "customer_id": customer_id}
        marker = f"ask_message:{customer_id}:{ask_message}"
        if self._has_recent_same_auto_reply(customer_id, ask_message):
            self._record_duplicate_auto_reply_skip(
                customer_id,
                0,
                ask_message,
                marker,
                marker,
            )
            self.db.commit()
            return {"status": "duplicate", "customer_id": customer_id}

        message, error = self._send_text(customer, ask_message)
        if error:
            follow_up = self._ensure_auto_reply_follow_up(
                customer,
                ask_message,
                marker,
                None,
                error,
            )
            self.db.commit()
            return {
                "status": "failed",
                "customer_id": customer_id,
                "follow_up_id": follow_up.id,
                "error": error,
            }

        assert message is not None
        closed_follow_ups = self._close_open_auto_reply_follow_ups(customer.id, [marker])
        self._record_auto_reply_follow_up(
            customer,
            ask_message,
            marker,
            None,
        )
        self.db.commit()
        return {
            "status": "sent",
            "customer_id": customer_id,
            "message_id": message.id,
            "closed_follow_ups": closed_follow_ups,
        }

    @staticmethod
    def _session_missing_auto_reply_marker(session_id: int, missing_fields: list[str]) -> str:
        payload = {
            "session_id": session_id,
            "missing_fields": [str(item) for item in missing_fields],
        }
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
        return f"business_session:{session_id}:auto_reply_draft:{digest}"

    @staticmethod
    def _legacy_session_missing_auto_reply_marker(session_id: int) -> str:
        return f"business_session:{session_id}:auto_reply_draft"
