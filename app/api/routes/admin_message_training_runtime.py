import sys
from pathlib import Path
from typing import Any

from app.api.routes.admin_message_training_paths import (
    _admin_settings,
    _load_training_report,
    _message_filter_paths,
)
from app.services.local_message_filter import (
    HybridMessageFilter,
    LocalMessageFilter,
    evaluate_filter,
    save_samples,
    train_evaluate_and_save,
    train_fasttext_model,
)


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _train_message_filter_samples(
    samples: list[tuple[str, str]],
    *,
    model_path: Path,
    fasttext_model_path: Path,
    report_path: Path,
    dataset_path: Path,
    threshold: float,
    train_fasttext: bool,
) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None]:
    _admin_attr("save_samples", save_samples)(samples, dataset_path)
    report = _admin_attr("train_evaluate_and_save", train_evaluate_and_save)(
        samples,
        model_path=model_path,
        report_path=report_path,
        threshold=threshold,
    )
    fasttext_report = None
    hybrid_metrics = None
    if train_fasttext:
        fasttext_report = _admin_attr("train_fasttext_model", train_fasttext_model)(
            samples,
            model_path=fasttext_model_path,
        )
        nb_model = _admin_attr("LocalMessageFilter", LocalMessageFilter).load(model_path)
        hybrid = HybridMessageFilter(nb_model, fasttext_model_path=fasttext_model_path)
        hybrid_metrics = _admin_attr("evaluate_filter", evaluate_filter)(hybrid, samples)
        report["fasttext"] = fasttext_report
        report["hybrid_metrics"] = hybrid_metrics
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return report, fasttext_report, hybrid_metrics
