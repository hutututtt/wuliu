from dataclasses import dataclass, field

from app.api.routes.admin_models import MessageTrainingAutoLabelRead
from app.services.local_message_filter import LABEL_BUSINESS


@dataclass
class _AutoLabelStats:
    scanned: int
    min_confidence: float
    business: int = 0
    other: int = 0
    skipped: int = 0
    changed_ids: list[int] = field(default_factory=list)

    @property
    def labeled(self) -> int:
        return len(self.changed_ids)


def _record_auto_label_skip(stats: _AutoLabelStats) -> None:
    stats.skipped += 1


def _record_auto_label_change(
    stats: _AutoLabelStats,
    *,
    message_id: int,
    label: str,
) -> None:
    stats.changed_ids.append(message_id)
    if label == LABEL_BUSINESS:
        stats.business += 1
    else:
        stats.other += 1


def _auto_label_log_changes(stats: _AutoLabelStats) -> dict[str, object]:
    return {
        "message_ids": stats.changed_ids[:200],
        "total_changed": stats.labeled,
        "business": stats.business,
        "other": stats.other,
        "skipped": stats.skipped,
        "min_confidence": stats.min_confidence,
    }


def _auto_label_summary(stats: _AutoLabelStats) -> str:
    return f"自动预标注训练消息：{stats.labeled} 条"


def _auto_label_result(stats: _AutoLabelStats) -> MessageTrainingAutoLabelRead:
    return MessageTrainingAutoLabelRead(
        scanned=stats.scanned,
        labeled=stats.labeled,
        business=stats.business,
        other=stats.other,
        skipped=stats.skipped,
        min_confidence=stats.min_confidence,
    )
