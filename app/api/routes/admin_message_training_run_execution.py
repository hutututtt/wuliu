from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.api.routes.admin_message_training_runtime import _train_message_filter_samples


def _run_message_filter_training(
    samples: list[tuple[str, str]],
    *,
    model_path: Path,
    fasttext_model_path: Path,
    report_path: Path,
    dataset_path: Path,
    threshold: float,
    train_fasttext: bool,
) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None]:
    try:
        return _train_message_filter_samples(
            samples,
            model_path=model_path,
            fasttext_model_path=fasttext_model_path,
            report_path=report_path,
            dataset_path=dataset_path,
            threshold=threshold,
            train_fasttext=train_fasttext,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
