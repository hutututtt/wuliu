from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import BusinessSession, FollowUp, Message
from app.services.business_session_service import BusinessSessionService
from app.services.contextual_understanding import ContextualUnderstandingService


class ReprocessService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.understanding = ContextualUnderstandingService(db)

    def reprocess_messages(
        self, limit: int = 500, message_ids: list[int] | None = None
    ) -> dict[str, int]:
        stmt = select(Message).where(
            Message.sender_type == "customer",
            or_(Message.content.is_not(None), Message.processed_content.is_not(None)),
        )
        if message_ids is not None:
            if not message_ids:
                return {
                    "processed": 0,
                    "business_updates": 0,
                    "ready_follow_ups": 0,
                    "missing_follow_ups": 0,
                }
            stmt = stmt.where(Message.id.in_(message_ids))
        messages = self.db.scalars(stmt.order_by(Message.created_at.asc()).limit(limit)).all()
        processed = 0
        business_updates = 0
        ready_follow_ups_before = self._ready_follow_up_count()
        missing_follow_ups_before = self._missing_follow_up_count()
        session_service = BusinessSessionService(self.db)
        for message in messages:
            session_service.reset_message_outputs(message.id)
            classification = self._reprocess_one(message, session_service)
            processed += 1
            if classification.classification in {"cargo", "driver", "update", "mixed"}:
                business_updates += 1
        ready_sessions = self.db.scalars(
            select(BusinessSession).where(BusinessSession.status.in_(["collecting", "ready"]))
        ).all()
        for session in ready_sessions:
            session_service.sync_session_follow_ups(session)
        self.db.commit()
        ready_follow_ups = self._ready_follow_up_count() - ready_follow_ups_before
        missing_follow_ups = self._missing_follow_up_count() - missing_follow_ups_before
        return {
            "processed": processed,
            "business_updates": business_updates,
            "ready_follow_ups": ready_follow_ups,
            "missing_follow_ups": missing_follow_ups,
        }

    def _reprocess_one(
        self,
        message: Message,
        session_service: BusinessSessionService,
    ):
        analysis_text = message.processed_content or message.content
        classification = self.understanding.understand(message.customer_id, analysis_text)
        message.raw_payload = self._clean_split_flags(message.raw_payload or {})
        message.classification = classification.classification
        message.parsed_result = classification.parsed_result
        message.parsing_meta = classification.meta or {}
        if classification.classification in {"cargo", "driver", "update", "mixed"}:
            session_service.apply_message(message)
        self.understanding.learning.learn_from_ai_result(
            message_id=message.id,
            customer_id=message.customer_id,
            text=analysis_text or "",
            classification=classification.classification,
            parsed_result=classification.parsed_result or {},
            source=str((classification.meta or {}).get("parse_source") or "rule"),
        )
        return classification

    @staticmethod
    def _clean_split_flags(raw_payload: dict) -> dict:
        cleaned = dict(raw_payload)
        for key in (
            "_split_parent_archived",
            "_split_child_count",
            "_segment_index",
            "_segment_count",
            "_split_from_message_id",
        ):
            cleaned.pop(key, None)
        return cleaned

    def _ready_follow_up_count(self) -> int:
        return (
            self.db.scalar(
                select(func.count())
                .select_from(FollowUp)
                .where(FollowUp.follow_type == "session_ready")
            )
            or 0
        )

    def _missing_follow_up_count(self) -> int:
        return (
            self.db.scalar(
                select(func.count())
                .select_from(FollowUp)
                .where(FollowUp.follow_type == "session_missing")
            )
            or 0
        )
