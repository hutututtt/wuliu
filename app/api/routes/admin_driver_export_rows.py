from collections.abc import Iterable

from sqlalchemy.orm import Session

from app.api.routes.admin_readers import customer_brief as _customer_brief
from app.models import Driver

_DRIVER_EXPORT_COLUMNS = (
    "ID",
    "客户ID",
    "客户名称",
    "客户电话",
    "状态",
    "司机",
    "手机号",
    "车牌",
    "车型",
    "车长",
    "载重",
    "当前位置",
    "当前位置详细地址",
    "去向",
    "去向详细地址",
    "可装时间",
    "备注",
)


def _driver_export_columns() -> list[str]:
    return list(_DRIVER_EXPORT_COLUMNS)


def _driver_export_rows(db: Session, drivers: Iterable[Driver]) -> list[list[object]]:
    return [
        [
            item.id,
            item.customer_id,
            *_customer_brief(db, item.customer_id),
            item.status,
            item.driver_name,
            item.phone,
            item.plate_number,
            item.truck_type,
            item.truck_length,
            item.capacity_ton,
            item.current_city,
            item.current_address,
            item.target_city,
            item.target_address,
            item.available_time,
            item.remark,
        ]
        for item in drivers
    ]
