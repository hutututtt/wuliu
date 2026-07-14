from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class MessageTrainingLabelUpdate(BaseModel):
    label: str | None = Field(default=None, pattern="^(business|other)$")
    note: str | None = Field(default=None, max_length=500)
    reprocess: bool = True


class MessageTrainingStatusRead(BaseModel):
    labeled_total: int
    business_total: int
    other_total: int
    auto_review_total: int = 0
    unlabeled_customer_messages: int
    min_recommended_samples: int
    ready_for_training: bool
    model_path: str
    fasttext_model_path: str
    report_path: str
    dataset_path: str
    model_exists: bool
    fasttext_model_exists: bool
    report_exists: bool
    updated_at: datetime | None = None
    report_metrics: dict[str, Any] | None = None
    hybrid_metrics: dict[str, Any] | None = None


class MessageTrainingRunRequest(BaseModel):
    train_fasttext: bool = True
    threshold: float = Field(default=0.65, ge=0.1, le=0.99)
    min_samples: int = Field(default=20, ge=1, le=100000)


class MessageTrainingSimulatedRunRequest(BaseModel):
    total: int = Field(default=10000, ge=100, le=100000)
    valid_ratio: float = Field(default=0.45, ge=0.05, le=0.95)
    train_fasttext: bool = True
    threshold: float = Field(default=0.65, ge=0.1, le=0.99)
    seed: int = Field(default=42, ge=1, le=1000000)


class MessageTrainingRunRead(BaseModel):
    trained: bool
    samples: int
    business_total: int
    other_total: int
    dataset_path: str
    model_path: str
    fasttext_model_path: str | None = None
    report_path: str
    metrics: dict[str, Any]
    hybrid_metrics: dict[str, Any] | None = None
    fasttext: dict[str, Any] | None = None


class MessageTrainingAutoLabelRequest(BaseModel):
    limit: int = Field(default=500, ge=1, le=5000)
    min_confidence: float = Field(default=0.95, ge=0.5, le=1.0)


class MessageTrainingAutoLabelRead(BaseModel):
    scanned: int
    labeled: int
    business: int
    other: int
    skipped: int
    min_confidence: float
