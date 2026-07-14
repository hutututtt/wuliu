from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.services.dedupe_service import DispatchDedupeService
from app.services.matching_service import MatchingService


def _auto_advance_run_matching(
    db: Session,
    *,
    admin_attr: Callable[[str, Any], Any],
) -> dict[str, int]:
    result = admin_attr("MatchingService", MatchingService)(db).match_all()
    admin_attr("DispatchDedupeService", DispatchDedupeService)(db).cleanup(commit=False)
    return {
        "created": int(result.get("created") or 0),
        "updated": int(result.get("updated") or 0),
        "skipped": int(result.get("skipped") or 0),
    }
