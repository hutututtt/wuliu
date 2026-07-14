from app.models import Cargo, Customer, Driver, MatchRecord, Vehicle


def _notice_readiness(customer: Customer | None) -> tuple[bool, str | None]:
    if customer is None:
        return False, "未绑定客户"
    if not customer.wecom_external_userid or customer.wecom_external_userid == "sys":
        return False, "缺企微客户ID"
    if not customer.wecom_open_kfid:
        return False, "缺客服账号"
    return True, None


def _match_business_notice_basic_block_reason(
    match: MatchRecord,
    cargo: Cargo | None,
    vehicle: Vehicle | None,
    driver: Driver | None,
) -> str | None:
    if cargo is None:
        return "货源不存在"
    if vehicle is None or driver is None:
        return "车源不存在"
    if match.status == "confirmed":
        return "匹配已确认，已进入成交跟进"
    if match.status in {"completed", "rejected", "superseded"}:
        return "匹配已关闭"
    if match.status == "recommended" and vehicle.status != "available":
        return "车源不可用"
    return None


def _match_business_notice_completeness_block_reason(
    completeness: dict,
) -> str | None:
    reasons = [
        str(item)
        for item in completeness.get("blocking_reasons", [])
        if str(item).strip()
    ]
    if reasons:
        return "；".join(reasons)
    return None
