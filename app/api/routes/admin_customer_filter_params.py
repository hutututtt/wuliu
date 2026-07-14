from dataclasses import dataclass

from app.api.routes.admin_customer_queries import _query_value


@dataclass(frozen=True)
class _CustomerFilterParams:
    q: str | None
    customer_type: str | None
    source_channel: str | None
    credit_level: str | None
    tag: str | None
    needs_reply: bool


@dataclass(frozen=True)
class _CustomerListParams(_CustomerFilterParams):
    limit: int
    offset: int


def _customer_filter_params(
    *,
    q: str | None,
    customer_type: str | None,
    source_channel: str | None,
    credit_level: str | None,
    tag: str | None,
    needs_reply: bool,
) -> _CustomerFilterParams:
    return _CustomerFilterParams(
        q=_query_value(q),
        customer_type=_query_value(customer_type),
        source_channel=_query_value(source_channel),
        credit_level=_query_value(credit_level),
        tag=_query_value(tag),
        needs_reply=bool(_query_value(needs_reply)),
    )


def _customer_list_params(
    *,
    q: str | None,
    customer_type: str | None,
    source_channel: str | None,
    credit_level: str | None,
    tag: str | None,
    needs_reply: bool,
    limit: int,
    offset: int,
) -> _CustomerListParams:
    params = _customer_filter_params(
        q=q,
        customer_type=customer_type,
        source_channel=source_channel,
        credit_level=credit_level,
        tag=tag,
        needs_reply=needs_reply,
    )
    return _CustomerListParams(
        q=params.q,
        customer_type=params.customer_type,
        source_channel=params.source_channel,
        credit_level=params.credit_level,
        tag=params.tag,
        needs_reply=params.needs_reply,
        limit=int(_query_value(limit) or 200),
        offset=int(_query_value(offset) or 0),
    )
