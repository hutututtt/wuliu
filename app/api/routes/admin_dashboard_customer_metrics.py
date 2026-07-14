from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.admin_dashboard_customer_type_counts import _customer_type_count_item
from app.api.routes.admin_dashboard_repeat_customers import _repeat_customer_count
from app.models import Cargo, Customer, Driver


def _repeat_customer_metrics(db: Session) -> tuple[int, int]:
    customer_activity = db.execute(
        select(
            Customer.id,
            func.count(func.distinct(Cargo.id)).label("cargo_count"),
            func.count(func.distinct(Driver.id)).label("driver_count"),
        )
        .outerjoin(Cargo, Cargo.customer_id == Customer.id)
        .outerjoin(Driver, Driver.customer_id == Customer.id)
        .group_by(Customer.id)
    ).all()
    repeat_customers = _repeat_customer_count(customer_activity)
    customer_total = db.scalar(select(func.count()).select_from(Customer)) or 0
    return repeat_customers, int(customer_total)


def _customer_type_counts(db: Session) -> list[dict[str, int | str]]:
    return [
        _customer_type_count_item(item)
        for item in db.execute(
            select(Customer.customer_type, func.count().label("total"))
            .group_by(Customer.customer_type)
            .order_by(func.count().desc())
        ).all()
    ]
