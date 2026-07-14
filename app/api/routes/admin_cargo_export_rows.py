from collections.abc import Iterable

from sqlalchemy.orm import Session

from app.api.routes.admin_readers import customer_brief as _customer_brief
from app.models import Cargo

_CARGO_EXPORT_COLUMNS = (
    "ID",
    "客户ID",
    "客户名称",
    "客户电话",
    "状态",
    "装货地",
    "卸货地",
    "货物",
    "重量",
    "体积",
    "车型",
    "车长",
    "装货时间",
    "备注",
)


def _cargo_export_columns() -> list[str]:
    return list(_CARGO_EXPORT_COLUMNS)


def _cargo_export_rows(db: Session, cargo: Iterable[Cargo]) -> list[list[object]]:
    return [
        [
            item.id,
            item.customer_id,
            *_customer_brief(db, item.customer_id),
            item.status,
            item.from_city,
            item.to_city,
            item.goods_name,
            item.weight_ton,
            item.volume_cbm,
            item.truck_type_required,
            item.truck_length_required,
            item.load_time,
            item.remark,
        ]
        for item in cargo
    ]
