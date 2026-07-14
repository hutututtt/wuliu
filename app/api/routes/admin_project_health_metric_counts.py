from sqlalchemy.orm import Session


def _metric_count(db: Session, stmt) -> int:
    return int(db.scalar(stmt) or 0)
