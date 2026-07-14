from sqlalchemy import select

from app.api.routes.admin_customer_query_values import _query_value
from app.api.routes.admin_utils import search_terms as _search_terms
from app.models import Customer


def _customer_stmt(
    *,
    customer_type: str | None = None,
    source_channel: str | None = None,
    credit_level: str | None = None,
):
    stmt = select(Customer)
    if customer_type:
        stmt = stmt.where(Customer.customer_type == customer_type)
    if source_channel:
        stmt = stmt.where(Customer.source_channel == source_channel)
    if credit_level:
        stmt = stmt.where(Customer.credit_level == credit_level)
    return stmt


def _filter_customers_by_terms(
    customers: list[Customer], *, q: str | None = None, tag: str | None = None
) -> list[Customer]:
    tag_term = tag.strip() if tag else None
    search_terms = _search_terms(q)
    if not tag_term and not search_terms:
        return customers

    def haystack(customer: Customer) -> list[str]:
        return [
            customer.name or "",
            customer.phone or "",
            customer.wecom_external_userid or "",
            customer.wecom_unionid or "",
            customer.customer_type or "",
            customer.source_channel or "",
            customer.credit_level or "",
            customer.remark or "",
            *(customer.tags or []),
        ]

    filtered = [
        customer
        for customer in customers
        if all(any(term in value for value in haystack(customer)) for term in search_terms)
    ]
    if tag_term:
        filtered = [
            customer
            for customer in filtered
            if any(tag_term in item for item in (customer.tags or []))
        ]
    return filtered
