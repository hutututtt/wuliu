from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session


def _dashboard_model_count(db: Session, model: Any, *criteria: Any) -> int:
    stmt = select(func.count()).select_from(model)
    for criterion in criteria:
        stmt = stmt.where(criterion)
    return int(db.scalar(stmt) or 0)
