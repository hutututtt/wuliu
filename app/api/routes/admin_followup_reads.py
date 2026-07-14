from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routes.admin_followup_read_results import (
    _customer_follow_up_rows,
    _follow_up_list_rows,
)
from app.db.session import get_db
from app.models import Customer
from app.schemas.follow_up import FollowUpRead

router = APIRouter()


@router.get("/follow-ups", response_model=list[FollowUpRead])
def list_follow_ups(
    status_filter: str | None = Query(default=None, alias="status"),
    customer_id: int | None = Query(default=None),
    follow_type: str | None = Query(default=None),
    due: str | None = Query(default=None, pattern="^(overdue|scheduled|unscheduled)$"),
    q: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[FollowUpRead]:
    return _follow_up_list_rows(
        db,
        status_filter=status_filter,
        customer_id=customer_id,
        follow_type=follow_type,
        due=due,
        q=q,
        limit=limit,
    )


@router.get("/customers/{customer_id}/follow-ups", response_model=list[FollowUpRead])
def list_customer_follow_ups(
    customer_id: int,
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> list[FollowUpRead]:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return _customer_follow_up_rows(
        db,
        customer_id=customer_id,
        status_filter=status_filter,
    )
