from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.routes import admin_customer_exports, admin_customer_reads, admin_customer_summary
from app.api.routes.admin_customer_exports import export_customers
from app.api.routes.admin_customer_resource_mutations import (
    _create_customer_resource,
    _update_customer_resource,
)
from app.api.routes.admin_customer_queries import (
    ACTIVE_NOTICE_MATCH_STATUSES,
    _customer_stmt,
    _ensure_unique_customer_identity,
    _filter_customers_by_terms,
    _notice_related_matches_for_customer,
    _query_value,
)
from app.api.routes.admin_customer_summary import (
    _match_read_facade,
    get_customer_summary,
)
from app.api.routes.admin_customer_reads import (
    get_customer,
    list_customer_messages,
    list_customers,
)
from app.db.session import get_db
from app.schemas.customer import CustomerCreate, CustomerRead, CustomerUpdate

router = APIRouter()
router.include_router(admin_customer_exports.router)
router.include_router(admin_customer_reads.router)
router.include_router(admin_customer_summary.router)


@router.post("/customers", response_model=CustomerRead, status_code=status.HTTP_201_CREATED)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)) -> CustomerRead:
    return _create_customer_resource(payload, db)


@router.patch("/customers/{customer_id}", response_model=CustomerRead)
def update_customer(
    customer_id: int, payload: CustomerUpdate, db: Session = Depends(get_db)
) -> CustomerRead:
    return _update_customer_resource(customer_id, payload, db)
