from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_dispatch_dedupe_results import (
    _dispatch_dedupe_log_changes,
    _dispatch_dedupe_read,
    _dispatch_dedupe_summary,
)
from app.api.routes.admin_models import DispatchDedupeRead
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db
from app.services.dedupe_service import DispatchDedupeService

router = APIRouter()


@router.post("/dispatch/dedupe", response_model=DispatchDedupeRead)
def dedupe_dispatch(db: Session = Depends(get_db)) -> DispatchDedupeRead:
    result = DispatchDedupeService(db).cleanup(commit=False)
    _log_operation(
        db,
        action="dedupe",
        entity_type="dispatch",
        entity_id=None,
        summary=_dispatch_dedupe_summary(result),
        changes=_dispatch_dedupe_log_changes(result),
    )
    db.commit()
    return _dispatch_dedupe_read(result)
