from collections import Counter

from fastapi import HTTPException

from app.services.local_message_filter import LABEL_BUSINESS, LABEL_OTHER


def _training_label_counts(samples: list[tuple[str, str]]) -> tuple[int, int]:
    label_counts = Counter(label for _, label in samples)
    return int(label_counts.get(LABEL_BUSINESS, 0)), int(label_counts.get(LABEL_OTHER, 0))


def _ensure_training_samples_ready(
    samples: list[tuple[str, str]],
    *,
    min_samples: int,
    business_total: int,
    other_total: int,
) -> None:
    if len(samples) < min_samples:
        raise HTTPException(
            status_code=400,
            detail=f"已标注样本 {len(samples)} 条，少于本次训练要求 {min_samples} 条",
        )
    if business_total == 0 or other_total == 0:
        raise HTTPException(status_code=400, detail="训练至少需要 business 和 other 两类样本")
