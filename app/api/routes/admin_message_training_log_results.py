from typing import Any


def _message_training_log_changes(
    *,
    samples: int,
    business_total: int,
    other_total: int,
    train_fasttext: bool,
    report: dict[str, Any],
    hybrid_metrics: dict[str, Any] | None,
) -> dict[str, object]:
    return {
        "samples": samples,
        "business_total": business_total,
        "other_total": other_total,
        "train_fasttext": train_fasttext,
        "metrics": report.get("metrics"),
        "hybrid_metrics": hybrid_metrics,
    }


def _message_training_summary(samples: int) -> str:
    return f"训练消息过滤模型：{samples} 条真实标注"


def _simulated_message_training_log_changes(
    *,
    samples: int,
    business_total: int,
    other_total: int,
    valid_ratio: float,
    train_fasttext: bool,
    report: dict[str, Any],
    hybrid_metrics: dict[str, Any] | None,
) -> dict[str, object]:
    changes = _message_training_log_changes(
        samples=samples,
        business_total=business_total,
        other_total=other_total,
        train_fasttext=train_fasttext,
        report=report,
        hybrid_metrics=hybrid_metrics,
    )
    changes["valid_ratio"] = valid_ratio
    return changes


def _simulated_message_training_summary(samples: int) -> str:
    return f"训练消息过滤模型：{samples} 条模拟样本"


def _message_training_label_log_changes(
    *,
    message_id: int,
    old_label: str | None,
    new_label: str | None,
    note: str | None,
) -> dict[str, object]:
    return {
        "message_id": message_id,
        "old_label": old_label,
        "new_label": new_label,
        "note": note,
    }


def _message_training_label_summary(*, message_id: int, label: str | None) -> str:
    return f"标注训练消息：#{message_id} {label or '清除'}"
