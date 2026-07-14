import json
from pathlib import Path

from alembic import command
from alembic.config import Config
import typer

from app.db.session import init_db as create_tables
from app.services.local_message_filter import (
    DEFAULT_DATASET_PATH,
    DEFAULT_FASTTEXT_MODEL_PATH,
    DEFAULT_MODEL_PATH,
    DEFAULT_REPORT_PATH,
    HybridMessageFilter,
    LocalMessageFilter,
    evaluate_filter,
    generate_simulated_samples,
    load_samples,
    save_samples,
    train_default_model,
    train_evaluate_and_save,
    train_fasttext_model,
)

cli = typer.Typer()


@cli.command()
def init_db() -> None:
    create_tables()
    typer.echo("Database tables created with the legacy local bootstrap.")


@cli.command()
def migrate_db(revision: str = typer.Option("head", help="Alembic revision to upgrade to.")) -> None:
    command.upgrade(Config("alembic.ini"), revision)
    typer.echo(f"Database migrated to {revision}.")


@cli.command()
def train_filter(
    dataset: str | None = typer.Option(
        None,
        help="JSONL file, each line: {\"text\":\"...\",\"label\":\"business|other\"}",
    ),
    output: str = typer.Option(str(DEFAULT_MODEL_PATH), help="Model output path."),
    fasttext_output: str = typer.Option(
        str(DEFAULT_FASTTEXT_MODEL_PATH),
        help="FastText model output path.",
    ),
    report: str = typer.Option(str(DEFAULT_REPORT_PATH), help="Training report path."),
    threshold: float = typer.Option(0.65, help="Business confidence threshold."),
    train_fasttext: bool = typer.Option(True, help="Also train FastText model."),
) -> None:
    samples = load_samples(Path(dataset)) if dataset else None
    if samples is None:
        train_default_model(Path(output))
        typer.echo(f"Message filter model saved: {output}")
        return
    training_report = train_evaluate_and_save(
        samples,
        model_path=Path(output),
        report_path=Path(report),
        threshold=threshold,
    )
    if train_fasttext:
        fasttext_report = train_fasttext_model(samples, model_path=Path(fasttext_output))
        nb_model = LocalMessageFilter.load(Path(output))
        hybrid = HybridMessageFilter(nb_model, fasttext_model_path=Path(fasttext_output))
        hybrid_metrics = evaluate_filter(hybrid, samples)
        training_report["fasttext"] = fasttext_report
        training_report["hybrid_metrics"] = hybrid_metrics
        Path(report).write_text(
            json.dumps(training_report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    typer.echo(f"Message filter model saved: {output}")
    if train_fasttext:
        typer.echo(f"FastText model saved: {fasttext_output}")
    typer.echo(f"Training report saved: {report}")
    typer.echo(training_report["metrics"])


@cli.command()
def generate_filter_data(
    total: int = typer.Option(10000, help="Total simulated messages."),
    valid_ratio: float = typer.Option(0.45, help="Business message ratio."),
    output: str = typer.Option(str(DEFAULT_DATASET_PATH), help="JSONL output path."),
    seed: int = typer.Option(42, help="Random seed."),
) -> None:
    samples = generate_simulated_samples(total=total, valid_ratio=valid_ratio, seed=seed)
    save_samples(samples, Path(output))
    business = sum(1 for _, label in samples if label == "business")
    other = len(samples) - business
    typer.echo(f"Generated {len(samples)} samples: business={business}, other={other}")
    typer.echo(f"Dataset saved: {output}")


@cli.command()
def train_filter_simulated(
    total: int = typer.Option(10000, help="Total simulated messages."),
    valid_ratio: float = typer.Option(0.45, help="Business message ratio."),
    dataset: str = typer.Option(str(DEFAULT_DATASET_PATH), help="Generated dataset path."),
    output: str = typer.Option(str(DEFAULT_MODEL_PATH), help="Model output path."),
    fasttext_output: str = typer.Option(
        str(DEFAULT_FASTTEXT_MODEL_PATH),
        help="FastText model output path.",
    ),
    report: str = typer.Option(str(DEFAULT_REPORT_PATH), help="Training report path."),
    threshold: float = typer.Option(0.65, help="Business confidence threshold."),
    seed: int = typer.Option(42, help="Random seed."),
) -> None:
    samples = generate_simulated_samples(total=total, valid_ratio=valid_ratio, seed=seed)
    save_samples(samples, Path(dataset))
    training_report = train_evaluate_and_save(
        samples,
        model_path=Path(output),
        report_path=Path(report),
        threshold=threshold,
        seed=seed,
    )
    fasttext_report = train_fasttext_model(samples, model_path=Path(fasttext_output))
    nb_model = LocalMessageFilter.load(Path(output))
    hybrid = HybridMessageFilter(nb_model, fasttext_model_path=Path(fasttext_output))
    hybrid_metrics = evaluate_filter(hybrid, samples)
    training_report["fasttext"] = fasttext_report
    training_report["hybrid_metrics"] = hybrid_metrics
    Path(report).write_text(
        json.dumps(training_report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    typer.echo(f"Dataset saved: {dataset}")
    typer.echo(f"Message filter model saved: {output}")
    typer.echo(f"FastText model saved: {fasttext_output}")
    typer.echo(f"Training report saved: {report}")
    typer.echo({"naive_bayes": training_report["metrics"], "hybrid": hybrid_metrics})


@cli.command()
def predict_filter(text: str) -> None:
    model = LocalMessageFilter.load(DEFAULT_MODEL_PATH)
    hybrid = HybridMessageFilter(model, fasttext_model_path=DEFAULT_FASTTEXT_MODEL_PATH)
    prediction = hybrid.predict(text)
    typer.echo(
        {
            "is_business": prediction.is_business,
            "confidence": prediction.confidence,
            "model_version": prediction.model_version,
            "strategy": prediction.strategy,
            "fasttext_label": prediction.fasttext_label,
            "fasttext_confidence": prediction.fasttext_confidence,
        }
    )


if __name__ == "__main__":
    cli()
