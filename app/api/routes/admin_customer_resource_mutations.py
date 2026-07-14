from sqlalchemy.orm import Session

from app.api.routes.admin_customer_mutations import (
    _apply_customer_update_data,
    _customer_create_data,
)
from app.api.routes.admin_customer_notice_sync import (
    _open_notice_block_follow_up_count,
    _sync_customer_notice_follow_ups,
    _unblocked_notice_follow_up_change,
)
from app.api.routes.admin_customer_queries import _ensure_unique_customer_identity
from app.api.routes.admin_readers import customer_read as _customer_read
from app.api.routes.admin_resource_guards import _customer_or_404
from app.api.routes.admin_resource_log_summaries import _customer_log_summary
from app.api.routes.admin_utils import change_set as _change_set
from app.api.routes.admin_utils import log_operation as _log_operation
from app.models import Customer
from app.schemas.customer import CustomerCreate, CustomerRead, CustomerUpdate


def _create_customer_resource(payload: CustomerCreate, db: Session) -> CustomerRead:
    data = _customer_create_data(payload.model_dump())
    _ensure_unique_customer_identity(
        db,
        phone=data.get("phone"),
        wecom_external_userid=data.get("wecom_external_userid"),
    )
    customer = Customer(**data)
    db.add(customer)
    db.flush()
    _log_operation(
        db,
        action="create",
        entity_type="customer",
        entity_id=customer.id,
        summary=_customer_log_summary("新增", customer),
        changes=data,
    )
    db.commit()
    db.refresh(customer)
    return _customer_read(db, customer)


def _update_customer_resource(
    customer_id: int,
    payload: CustomerUpdate,
    db: Session,
) -> CustomerRead:
    customer = _customer_or_404(db, customer_id)
    data = payload.model_dump(exclude_unset=True)
    _ensure_unique_customer_identity(
        db,
        phone=data.get("phone"),
        wecom_external_userid=data.get("wecom_external_userid"),
        exclude_customer_id=customer_id,
    )
    changes = _change_set(customer, data)
    _apply_customer_update_data(customer, data)
    notice_follow_ups_before = _open_notice_block_follow_up_count(db, customer.id)
    db.flush()
    _sync_customer_notice_follow_ups(db, customer.id)
    notice_follow_ups_after = _open_notice_block_follow_up_count(db, customer.id)
    if changes:
        unblocked_notice_change = _unblocked_notice_follow_up_change(
            notice_follow_ups_before,
            notice_follow_ups_after,
        )
        if unblocked_notice_change:
            changes["unblocked_notice_follow_ups"] = unblocked_notice_change
        _log_operation(
            db,
            action="update",
            entity_type="customer",
            entity_id=customer.id,
            summary=_customer_log_summary("更新", customer),
            changes=changes,
        )
    db.commit()
    db.refresh(customer)
    return _customer_read(db, customer)
