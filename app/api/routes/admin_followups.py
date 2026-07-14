from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.routes import admin_followup_exports, admin_followup_reads
from app.api.routes.admin_followup_exports import export_follow_ups
from app.api.routes.admin_followup_log_summaries import _follow_up_log_summary
from app.api.routes.admin_followup_queries import (
    follow_up_read,
    follow_up_read_rows,
    follow_up_stmt,
)
from app.api.routes.admin_followup_reads import list_customer_follow_ups, list_follow_ups
from app.api.routes.admin_followup_session_sync import sync_follow_up_business_session
from app.api.routes.admin_utils import (
    change_set as _change_set,
    log_operation as _log_operation,
)
from app.db.session import get_db
from app.models import Customer, FollowUp
from app.schemas.follow_up import FollowUpCreate, FollowUpRead, FollowUpUpdate

router = APIRouter()
router.include_router(admin_followup_exports.router)
router.include_router(admin_followup_reads.router)


@router.post(
    "/customers/{customer_id}/follow-ups",
    response_model=FollowUpRead,
    status_code=status.HTTP_201_CREATED,
)
def create_follow_up(
    customer_id: int, payload: FollowUpCreate, db: Session = Depends(get_db)
) -> FollowUpRead:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    follow_up = FollowUp(customer_id=customer_id, status="open", **payload.model_dump())
    db.add(follow_up)
    db.flush()
    _log_operation(
        db,
        action="create",
        entity_type="follow_up",
        entity_id=follow_up.id,
        summary=_follow_up_log_summary("新增", follow_up),
        changes=payload.model_dump(),
    )
    db.commit()
    db.refresh(follow_up)
    return follow_up_read(db, follow_up)


@router.patch("/follow-ups/{follow_up_id}", response_model=FollowUpRead)
def update_follow_up(
    follow_up_id: int, payload: FollowUpUpdate, db: Session = Depends(get_db)
) -> FollowUpRead:
    follow_up = db.get(FollowUp, follow_up_id)
    if follow_up is None:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    data = payload.model_dump(exclude_unset=True)
    if data.get("status") == "done" and "completed_at" not in data:
        data["completed_at"] = datetime.now(UTC).replace(tzinfo=None)
    if data.get("status") == "open" and "completed_at" not in data:
        data["completed_at"] = None
    changes = _change_set(follow_up, data)
    for key, value in data.items():
        setattr(follow_up, key, value)
    sync_follow_up_business_session(follow_up, data.get("status"), db)
    if changes:
        _log_operation(
            db,
            action="update",
            entity_type="follow_up",
            entity_id=follow_up.id,
            summary=_follow_up_log_summary("更新", follow_up),
            changes=changes,
        )
    db.commit()
    db.refresh(follow_up)
    return follow_up_read(db, follow_up)
