from __future__ import annotations

import json
import shutil
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import func, or_, select

from app.api.routes.admin import (
    auto_advance_dispatch,
    get_alerts,
    get_dashboard,
    list_match_notices,
    _match_read,
)
from app.api.routes.admin_models import DispatchAutoAdvanceRequest
from app.api.routes.admin_notice_helpers import build_match_notice, mark_match_notice
from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.models import (
    BusinessSession,
    Cargo,
    Customer,
    Driver,
    FollowUp,
    MatchRecord,
    Message,
    OperationLog,
    Vehicle,
)
from app.services.business_session_service import BusinessSessionService
from app.services.matching_service import (
    MatchingService,
    ensure_match_confirmed_follow_ups,
    mark_match_superseded,
)
from app.services.message_ingest import MessageIngestService
from app.services.session_completion import session_completion


RUN_ID = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
SIM_TAG = f"SIM_FULL_NONSTANDARD_{RUN_ID}"
OPEN_KFID = f"wkf_sim_nonstandard_{RUN_ID}"
BASE_TIME = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
REPORT_PATH = Path(f"data/full_nonstandard_system_simulation_report_{RUN_ID}.json")
LATEST_REPORT_PATH = Path("data/full_nonstandard_system_simulation_report_latest.json")


def dt(hours: float) -> datetime:
    return BASE_TIME + timedelta(hours=hours)


def money(value: float | int | None) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def decimal_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: decimal_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [decimal_safe(item) for item in value]
    return value


def backup_database() -> str | None:
    if not settings.database_url.startswith("sqlite:///"):
        return None
    db_path = Path(settings.database_url.removeprefix("sqlite:///"))
    if not db_path.exists():
        return None
    backup_path = db_path.with_name(f"{db_path.name}.backup_{RUN_ID}_before_nonstandard_sim")
    shutil.copy2(db_path, backup_path)
    return str(backup_path)


def count_rows(db) -> dict[str, int]:
    models = {
        "customers": Customer,
        "messages": Message,
        "business_sessions": BusinessSession,
        "cargo": Cargo,
        "drivers": Driver,
        "vehicles": Vehicle,
        "match_records": MatchRecord,
        "follow_ups": FollowUp,
        "operation_logs": OperationLog,
    }
    return {
        name: int(db.scalar(select(func.count()).select_from(model)) or 0)
        for name, model in models.items()
    }


def count_delta(before: dict[str, int], after: dict[str, int]) -> dict[str, int]:
    return {key: after.get(key, 0) - before.get(key, 0) for key in sorted(after)}


def status_counts(db, model, field: str = "status", *, sim_only: bool = False) -> dict[str, int]:
    column = getattr(model, field)
    stmt = select(column, func.count()).group_by(column)
    if sim_only:
        if model is Customer:
            stmt = stmt.where(Customer.remark.contains(SIM_TAG))
        elif model is Message:
            stmt = stmt.where(Message.external_msg_id.contains(SIM_TAG))
        elif model is BusinessSession:
            stmt = stmt.where(
                BusinessSession.customer_id.in_(
                    select(Customer.id).where(Customer.remark.contains(SIM_TAG))
                )
            )
        elif model is Cargo:
            stmt = stmt.where(Cargo.remark.contains(SIM_TAG))
        elif model is Driver:
            stmt = stmt.where(Driver.remark.contains(SIM_TAG))
        elif model is Vehicle:
            stmt = stmt.where(Vehicle.remark.contains(SIM_TAG))
        elif model is MatchRecord:
            stmt = stmt.where(
                or_(
                    MatchRecord.cargo_id.in_(
                        select(Cargo.id).where(Cargo.remark.contains(SIM_TAG))
                    ),
                    MatchRecord.vehicle_id.in_(
                        select(Vehicle.id).where(Vehicle.remark.contains(SIM_TAG))
                    ),
                )
            )
        elif model is FollowUp:
            stmt = stmt.where(FollowUp.content.contains(SIM_TAG))
    return {str(key): int(count) for key, count in db.execute(stmt).all()}


def create_customer(
    db,
    *,
    code: str,
    name: str,
    phone: str | None,
    customer_type: str = "unknown",
    has_wecom: bool = True,
    credit_level: str = "B",
    tags: list[str] | None = None,
) -> Customer:
    customer = Customer(
        customer_type=customer_type,
        name=f"{name}-{RUN_ID[-6:]}",
        phone=phone,
        wecom_external_userid=f"{SIM_TAG}_{code}" if has_wecom else None,
        wecom_open_kfid=OPEN_KFID if has_wecom else None,
        source_channel="nonstandard_simulation",
        credit_level=credit_level,
        tags=[SIM_TAG, *(tags or [])],
        common_routes=[],
        remark=f"{SIM_TAG} simulated nonstandard customer",
    )
    db.add(customer)
    db.flush()
    return customer


def create_manual_cargo(
    db,
    customer: Customer,
    *,
    from_city: str,
    to_city: str,
    goods_name: str,
    weight_ton: float | None,
    truck_type: str | None,
    truck_length: str | None,
    load_hours: float,
    from_address: str | None = None,
    to_address: str | None = None,
    status: str = "pending_match",
    remark: str = "",
) -> Cargo:
    cargo = Cargo(
        customer_id=customer.id,
        status=status,
        from_city=from_city,
        from_address=from_address or f"{from_city}{RUN_ID[-4:]}模拟装货点",
        to_city=to_city,
        to_address=to_address or f"{to_city}{RUN_ID[-4:]}模拟卸货点",
        goods_name=goods_name,
        weight_ton=money(weight_ton),
        truck_type_required=truck_type,
        truck_length_required=truck_length,
        load_time=dt(load_hours),
        remark=f"{SIM_TAG} {remark}".strip(),
    )
    db.add(cargo)
    db.flush()
    return cargo


def create_manual_vehicle(
    db,
    customer: Customer,
    *,
    driver_name: str,
    phone: str,
    plate_number: str,
    truck_type: str,
    truck_length: str,
    capacity_ton: float,
    current_city: str,
    target_city: str,
    available_hours: float,
    current_address: str | None = None,
    target_address: str | None = None,
    status: str = "available",
    credit_level: str = "B",
) -> tuple[Driver, Vehicle]:
    driver = Driver(
        customer_id=customer.id,
        driver_name=driver_name,
        phone=phone,
        credit_level=credit_level,
        remark=f"{SIM_TAG} simulated nonstandard driver",
    )
    db.add(driver)
    db.flush()
    vehicle = Vehicle(
        driver_id=driver.id,
        plate_number=plate_number,
        truck_type=truck_type,
        truck_length=truck_length,
        capacity_ton=money(capacity_ton),
        current_city=current_city,
        current_address=current_address or f"{current_city}{RUN_ID[-4:]}模拟停车点",
        target_city=target_city,
        target_address=target_address or f"{target_city}{RUN_ID[-4:]}模拟方向",
        status=status,
        available_time=dt(available_hours),
        remark=f"{SIM_TAG} simulated nonstandard vehicle",
    )
    db.add(vehicle)
    db.flush()
    return driver, vehicle


MESSAGE_SCENARIOS = [
    {
        "code": "cargo_factory_oral",
        "customer": "cargo_factory",
        "text": "哥，明早厂里催，建龙/高义那边三十来吨卷子，先奔郑州吧，十三高栏能装就行，价别太猛",
        "expect": "cargo-ish, ambiguous factory/address, likely DeepSeek enrichment",
    },
    {
        "code": "cargo_typo_city",
        "customer": "cargo_typo",
        "text": "太源到上诲，冷货八九吨，九六冷藏，明儿一早，地址晚点补，电话就是这个号",
        "expect": "typo cities, oral weight, may expose cargo/driver confusion",
    },
    {
        "code": "driver_direction_set",
        "customer": "driver_direction",
        "text": "晋L77A88空着，临汾这边，13高栏，三十多吨没问题，郑州/周口方向都中，今天黑了前能走",
        "expect": "driver with dialect, direction set, DeepSeek should enrich",
    },
    {
        "code": "driver_cold_machine",
        "customer": "driver_cold",
        "text": "车在太原南，9米6冷机，去沪苏杭都行，八吨小意思，明早八点后",
        "expect": "driver with shorthand destination and vehicle synonym",
    },
    {
        "code": "mixed_one_line",
        "customer": "mixed_broker",
        "text": "我这边一票济南到青岛十二吨日化，另有个9米6厢车也在济南，司机说能顺到青岛，两个都先记上",
        "expect": "mixed cargo and driver, useful to find misclassification",
    },
    {
        "code": "update_reference",
        "customer": "cargo_factory",
        "text": "刚那个别去郑州了，改周口，装货还是老地方，吨位不变，越快越好",
        "expect": "reference/update, should avoid writing to unrelated session",
    },
    {
        "code": "cargo_noisy_phone",
        "customer": "cargo_noisy",
        "text": "不是广告哈，侯马北那个场子有十几吨破碎料，去西安周边，4.2箱货也行，手机发过了别问我第二遍",
        "expect": "noisy cargo, missing exact phone and time",
    },
    {
        "code": "driver_nationwide",
        "customer": "driver_nationwide",
        "text": "鲁A58K20刚卸完在济南，板车13.75，30吨以内，全国都能跑，今晚十一点以后",
        "expect": "driver nationwide, length parsing and relative time",
    },
    {
        "code": "chat_noise",
        "customer": "chat_noise",
        "text": "老板你先别催哈，我问问厂里，刚才那个价有点玄乎，等我两分钟",
        "expect": "chat/noise should not create business",
    },
    {
        "code": "cancel_noise",
        "customer": "cargo_noisy",
        "text": "这票先黄了，厂里不发了，前面那个匹配先别通知",
        "expect": "cancel intent",
    },
]


def simulation_customers(db) -> dict[str, Customer]:
    specs = {
        "cargo_factory": ("非标钢卷货主", "13970010001"),
        "cargo_typo": ("错字冷链货主", "13970010002"),
        "driver_direction": ("方向集合司机", "13970020001"),
        "driver_cold": ("冷机司机", "13970020002"),
        "mixed_broker": ("混合信息部", "13970030001"),
        "cargo_noisy": ("噪声货主", "13970010003"),
        "driver_nationwide": ("全国板车司机", "13970020003"),
        "chat_noise": ("纯闲聊客户", "13970040001"),
    }
    return {
        code: create_customer(db, code=code, name=name, phone=phone)
        for code, (name, phone) in specs.items()
    }


def ingest_nonstandard_messages(db, customers: dict[str, Customer]) -> list[dict[str, Any]]:
    ingest = MessageIngestService(db)
    rows: list[dict[str, Any]] = []
    for index, sample in enumerate(MESSAGE_SCENARIOS, start=1):
        customer = customers[sample["customer"]]
        message = ingest.ingest_message(
            external_userid=customer.wecom_external_userid,
            open_kfid=customer.wecom_open_kfid,
            external_msg_id=f"{SIM_TAG}_{index}_{sample['code']}",
            msg_type="text",
            content=sample["text"],
            raw_payload={
                "simulation_tag": SIM_TAG,
                "scenario": sample["code"],
                "expect": sample["expect"],
            },
        )
        session = db.scalar(
            select(BusinessSession)
            .where(BusinessSession.last_message_id == message.id)
            .order_by(BusinessSession.id.desc())
            .limit(1)
        )
        rows.append(
            {
                "code": sample["code"],
                "text": sample["text"],
                "expect": sample["expect"],
                "message_id": message.id,
                "customer_id": customer.id,
                "classification": message.classification,
                "parse_source": (message.parsing_meta or {}).get("parse_source"),
                "parsed_result": decimal_safe(message.parsed_result or {}),
                "session": session_snapshot(session) if session else None,
            }
        )
    return rows


def session_snapshot(session: BusinessSession | None) -> dict[str, Any] | None:
    if not session:
        return None
    completion = session_completion(session.session_type, session.state or {})
    return {
        "id": session.id,
        "type": session.session_type,
        "status": session.status,
        "completion_percent": completion["completion_percent"],
        "missing_fields": completion["missing_fields"],
        "state": decimal_safe(session.state or {}),
    }


def commit_sim_ready_sessions(db, customers: dict[str, Customer]) -> list[dict[str, Any]]:
    service = BusinessSessionService(db)
    customer_ids = [customer.id for customer in customers.values()]
    sessions = db.scalars(
        select(BusinessSession)
        .where(
            BusinessSession.customer_id.in_(customer_ids),
            BusinessSession.status == "ready",
        )
        .order_by(BusinessSession.id.asc())
    ).all()
    results = []
    for session in sessions:
        try:
            results.append({"session_id": session.id, **service.commit_session(session)})
        except Exception as exc:
            results.append({"session_id": session.id, "error": str(exc)})
    return results


def create_manual_dispatch_scenarios(db) -> dict[str, Any]:
    customers = {
        "cargo_confirm": create_customer(
            db,
            code="manual_cargo_confirm",
            name="人工确认货主",
            phone="13970110001",
            customer_type="cargo_owner",
            credit_level="A",
        ),
        "cargo_complete": create_customer(
            db,
            code="manual_cargo_complete",
            name="已完成货主",
            phone="13970110002",
            customer_type="cargo_owner",
            credit_level="A",
        ),
        "cargo_failed": create_customer(
            db,
            code="manual_cargo_failed",
            name="通知失败货主",
            phone="13970110003",
            customer_type="cargo_owner",
        ),
        "cargo_blocked_identity": create_customer(
            db,
            code="manual_cargo_blocked_identity",
            name="缺企微货主",
            phone="13970110004",
            customer_type="cargo_owner",
            has_wecom=False,
        ),
        "cargo_missing_info": create_customer(
            db,
            code="manual_cargo_missing_info",
            name="缺资料货主",
            phone="13970110005",
            customer_type="cargo_owner",
        ),
        "cargo_low_quality": create_customer(
            db,
            code="manual_cargo_low_quality",
            name="低质量坐标货主",
            phone="13970110006",
            customer_type="cargo_owner",
        ),
        "driver_confirm": create_customer(
            db,
            code="manual_driver_confirm",
            name="人工确认司机",
            phone="13970120001",
            customer_type="driver",
            credit_level="A",
        ),
        "driver_complete": create_customer(
            db,
            code="manual_driver_complete",
            name="已完成司机",
            phone="13970120002",
            customer_type="driver",
            credit_level="A",
        ),
        "driver_failed": create_customer(
            db,
            code="manual_driver_failed",
            name="通知失败司机",
            phone="13970120003",
            customer_type="driver",
        ),
        "driver_blocked": create_customer(
            db,
            code="manual_driver_blocked",
            name="阻塞司机",
            phone="13970120004",
            customer_type="driver",
        ),
        "driver_missing_info": create_customer(
            db,
            code="manual_driver_missing_info",
            name="缺资料司机",
            phone="13970120005",
            customer_type="driver",
        ),
        "driver_risk": create_customer(
            db,
            code="manual_driver_risk",
            name="风险司机",
            phone="13970120006",
            customer_type="driver",
            credit_level="C",
            tags=["risk"],
        ),
    }
    cargos = {
        "confirm": create_manual_cargo(
            db,
            customers["cargo_confirm"],
            from_city="济南",
            to_city="青岛",
            goods_name="日化用品",
            weight_ton=12,
            truck_type="厢车",
            truck_length="9.6米",
            load_hours=8,
        ),
        "complete": create_manual_cargo(
            db,
            customers["cargo_complete"],
            from_city="杭州",
            to_city="宁波",
            goods_name="家电",
            weight_ton=10,
            truck_type="厢车",
            truck_length="9.6米",
            load_hours=-4,
        ),
        "failed": create_manual_cargo(
            db,
            customers["cargo_failed"],
            from_city="南京",
            to_city="合肥",
            goods_name="建材",
            weight_ton=20,
            truck_type="高栏",
            truck_length="13米",
            load_hours=16,
        ),
        "blocked_identity": create_manual_cargo(
            db,
            customers["cargo_blocked_identity"],
            from_city="郑州",
            to_city="西安",
            goods_name="机械设备",
            weight_ton=18,
            truck_type="平板",
            truck_length="13米",
            load_hours=20,
        ),
        "missing_info": create_manual_cargo(
            db,
            customers["cargo_missing_info"],
            from_city="太原",
            to_city="上海",
            goods_name="冷链食品",
            weight_ton=None,
            truck_type="冷藏",
            truck_length="9.6米",
            load_hours=24,
            remark="故意缺重量，测试资料阻塞",
        ),
        "low_quality": create_manual_cargo(
            db,
            customers["cargo_low_quality"],
            from_city="建龙或高义",
            to_city="郑州周边",
            goods_name="钢卷",
            weight_ton=30,
            truck_type="高栏",
            truck_length="13米",
            load_hours=18,
            from_address="建龙或高义厂区",
            to_address="郑州周边哪个园区都行",
            remark="故意地点含糊，测试地图质量",
        ),
    }
    vehicles: dict[str, Vehicle] = {}
    _, vehicles["confirm"] = create_manual_vehicle(
        db,
        customers["driver_confirm"],
        driver_name="孙师傅",
        phone="13970120001",
        plate_number="鲁A88S66",
        truck_type="厢车",
        truck_length="9.6米",
        capacity_ton=15,
        current_city="济南",
        target_city="青岛",
        available_hours=7,
        credit_level="A",
    )
    _, vehicles["complete"] = create_manual_vehicle(
        db,
        customers["driver_complete"],
        driver_name="陈师傅",
        phone="13970120002",
        plate_number="浙A19C80",
        truck_type="厢车",
        truck_length="9.6米",
        capacity_ton=12,
        current_city="杭州",
        target_city="宁波",
        available_hours=-5,
        credit_level="A",
    )
    _, vehicles["failed"] = create_manual_vehicle(
        db,
        customers["driver_failed"],
        driver_name="钱师傅",
        phone="13970120003",
        plate_number="苏A45N66",
        truck_type="高栏",
        truck_length="13米",
        capacity_ton=25,
        current_city="南京",
        target_city="合肥",
        available_hours=14,
    )
    _, vehicles["blocked"] = create_manual_vehicle(
        db,
        customers["driver_blocked"],
        driver_name="李师傅",
        phone="13970120004",
        plate_number="豫A56P88",
        truck_type="平板",
        truck_length="13米",
        capacity_ton=25,
        current_city="郑州",
        target_city="西安",
        available_hours=18,
    )
    _, vehicles["missing_info"] = create_manual_vehicle(
        db,
        customers["driver_missing_info"],
        driver_name="赵师傅",
        phone="13970120005",
        plate_number="晋A33B22",
        truck_type="冷藏",
        truck_length="9.6米",
        capacity_ton=10,
        current_city="太原",
        target_city="上海",
        available_hours=20,
    )
    _, vehicles["risk"] = create_manual_vehicle(
        db,
        customers["driver_risk"],
        driver_name="风险司机",
        phone="13970120006",
        plate_number="豫C00R66",
        truck_type="高栏",
        truck_length="13米",
        capacity_ton=30,
        current_city="临汾",
        target_city="郑州",
        available_hours=16,
        credit_level="C",
    )
    db.commit()
    return {"customers": customers, "cargos": cargos, "vehicles": vehicles}


def active_match_for_pair(db, cargo: Cargo, vehicle: Vehicle) -> MatchRecord | None:
    return db.scalar(
        select(MatchRecord)
        .where(
            MatchRecord.cargo_id == cargo.id,
            MatchRecord.vehicle_id == vehicle.id,
            MatchRecord.status.in_(["recommended", "confirmed", "completed"]),
        )
        .order_by(MatchRecord.score.desc(), MatchRecord.id.desc())
        .limit(1)
    )


def mark_notice_state(
    db,
    match: MatchRecord,
    target: str,
    status_value: str,
    *,
    manual: bool = False,
    error: str | None = None,
) -> None:
    cargo = db.get(Cargo, match.cargo_id)
    vehicle = db.get(Vehicle, match.vehicle_id)
    driver = vehicle.driver if vehicle else None
    cargo_customer = db.get(Customer, cargo.customer_id) if cargo and cargo.customer_id else None
    driver_customer = db.get(Customer, driver.customer_id) if driver and driver.customer_id else None
    if cargo is None or driver is None:
        return
    content = build_match_notice(target, cargo, driver, match, cargo_customer, driver_customer)
    meta: dict[str, Any] = {}
    if manual:
        meta.update(
            {
                "manual": True,
                "manual_note": f"{SIM_TAG} 电话/私微人工通知",
                "manual_sent_at": datetime.now(UTC).isoformat(),
            }
        )
    if error:
        meta.update(
            {
                "last_error": error,
                "last_error_code": "sim_wecom_error",
                "last_failed_at": datetime.now(UTC).isoformat(),
            }
        )
    mark_match_notice(db, match.id, target, status_value, content, meta=meta)


def enrich_dispatch_states(db, manual: dict[str, Any]) -> dict[str, Any]:
    match_result = MatchingService(db).match_all()
    db.flush()
    picked: dict[str, int | None] = {}
    cargos = manual["cargos"]
    vehicles = manual["vehicles"]

    confirmed = active_match_for_pair(db, cargos["confirm"], vehicles["confirm"])
    if confirmed:
        confirmed.status = "confirmed"
        confirmed.confirmed_at = datetime.now(UTC).replace(tzinfo=None)
        cargos["confirm"].status = "matched"
        vehicles["confirm"].status = "on_trip"
        mark_notice_state(db, confirmed, "cargo", "sent")
        mark_notice_state(db, confirmed, "driver", "sent", manual=True)
        ensure_match_confirmed_follow_ups(db, confirmed, cargos["confirm"], vehicles["confirm"])
        picked["confirmed"] = confirmed.id
    else:
        picked["confirmed"] = None

    completed = active_match_for_pair(db, cargos["complete"], vehicles["complete"])
    if completed:
        completed.status = "completed"
        completed.confirmed_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=2)
        completed.closed_at = datetime.now(UTC).replace(tzinfo=None)
        cargos["complete"].status = "completed"
        vehicles["complete"].status = "available"
        vehicles["complete"].current_city = cargos["complete"].to_city
        vehicles["complete"].target_city = None
        mark_notice_state(db, completed, "cargo", "sent")
        mark_notice_state(db, completed, "driver", "sent")
        picked["completed"] = completed.id
    else:
        picked["completed"] = None

    failed = active_match_for_pair(db, cargos["failed"], vehicles["failed"])
    if failed:
        mark_notice_state(db, failed, "cargo", "failed", error="模拟：企微会话已过期")
        mark_notice_state(db, failed, "driver", "drafted")
        picked["failed_notice"] = failed.id
    else:
        picked["failed_notice"] = None

    blocked_identity = active_match_for_pair(db, cargos["blocked_identity"], vehicles["blocked"])
    picked["blocked_identity"] = blocked_identity.id if blocked_identity else None

    missing_info = active_match_for_pair(db, cargos["missing_info"], vehicles["missing_info"])
    picked["missing_info"] = missing_info.id if missing_info else None

    low_quality = active_match_for_pair(db, cargos["low_quality"], vehicles["risk"])
    picked["low_quality"] = low_quality.id if low_quality else None

    if confirmed:
        conflicts = db.scalars(
            select(MatchRecord).where(
                MatchRecord.id != confirmed.id,
                MatchRecord.status == "recommended",
                or_(
                    MatchRecord.cargo_id == confirmed.cargo_id,
                    MatchRecord.vehicle_id == confirmed.vehicle_id,
                ),
            )
        ).all()
        for conflict in conflicts:
            mark_match_superseded(conflict, f"{SIM_TAG} confirmed conflict")

    db.add(
        FollowUp(
            customer_id=manual["customers"]["cargo_failed"].id,
            status="open",
            follow_type="manual",
            title="模拟人工复核：非标客户催促改时间",
            content=f"{SIM_TAG}\n客户话术里时间口语化，请人工确认装货时间。",
            due_at=dt(2),
        )
    )
    db.add(
        OperationLog(
            actor="simulation",
            action="simulate",
            entity_type="system",
            entity_id=None,
            summary="非标准全链路模拟数据已生成",
            changes={"simulation_tag": SIM_TAG, "picked_matches": picked},
        )
    )
    db.commit()
    return {"match_all": match_result, "picked": picked}


def sim_match_ids(db) -> list[int]:
    return [
        int(item)
        for item in db.scalars(
            select(MatchRecord.id)
            .where(
                or_(
                    MatchRecord.cargo_id.in_(
                        select(Cargo.id).where(Cargo.remark.contains(SIM_TAG))
                    ),
                    MatchRecord.vehicle_id.in_(
                        select(Vehicle.id).where(Vehicle.remark.contains(SIM_TAG))
                    ),
                )
            )
            .order_by(MatchRecord.score.desc(), MatchRecord.id.asc())
        ).all()
    ]


def sim_session_ids(db, customers: dict[str, Customer]) -> list[int]:
    customer_ids = [customer.id for customer in customers.values()]
    return [
        int(item)
        for item in db.scalars(
            select(BusinessSession.id)
            .where(BusinessSession.customer_id.in_(customer_ids))
            .order_by(BusinessSession.id.asc())
        ).all()
    ]


def sample_match_reads(db, limit: int = 12) -> list[dict[str, Any]]:
    ids = sim_match_ids(db)[:limit]
    reads = []
    for match_id in ids:
        match = db.get(MatchRecord, match_id)
        if not match:
            continue
        item = _match_read(db, match).model_dump()
        reads.append(decimal_safe(item))
    return reads


def notice_summary(db) -> dict[str, Any]:
    statuses = {}
    examples = {}
    for status_value in ["failed", "drafted", "blocked", "sent", "unnotified"]:
        items = list_match_notices(status_filter=status_value, target=None, limit=30, db=db)
        sim_items = [item for item in items if item.match_id in set(sim_match_ids(db))]
        statuses[status_value] = len(sim_items)
        examples[status_value] = [
            decimal_safe(item.model_dump())
            for item in sim_items[:3]
        ]
    return {"statuses": statuses, "examples": examples}


def write_report(report: dict[str, Any]) -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(report, ensure_ascii=False, indent=2, default=str)
    REPORT_PATH.write_text(payload, encoding="utf-8")
    LATEST_REPORT_PATH.write_text(payload, encoding="utf-8")


def main() -> None:
    init_db()
    backup_path = backup_database()
    with SessionLocal() as db:
        before = count_rows(db)
        cache_before = cache_size()
        customers = simulation_customers(db)
        db.commit()

        message_results = ingest_nonstandard_messages(db, customers)
        committed_sessions = commit_sim_ready_sessions(db, customers)
        manual = create_manual_dispatch_scenarios(db)
        dispatch_enrichment = enrich_dispatch_states(db, manual)

        auto_advance = auto_advance_dispatch(
            DispatchAutoAdvanceRequest(
                commit_ready_sessions=True,
                run_matching=True,
                draft_notices=True,
                draft_missing_replies=True,
                session_limit=500,
                match_limit=1000,
            ),
            db,
        )

        after = count_rows(db)
        dashboard = get_dashboard(db)
        alerts = get_alerts(db)
        cache_after = cache_size()
        parse_source_counts = Counter(
            str(item.get("parse_source") or "missing") for item in message_results
        )
        classification_counts = Counter(
            str(item.get("classification") or "missing") for item in message_results
        )

        report = {
            "tag": SIM_TAG,
            "generated_at": datetime.now(UTC).isoformat(),
            "database_url": settings.database_url,
            "backup_path": backup_path,
            "deepseek_configured": bool(
                settings.ai_api_key and settings.ai_provider.lower() == "deepseek"
            ),
            "ai_provider": settings.ai_provider,
            "ai_model": settings.ai_model,
            "ai_cache_size_before": cache_before,
            "ai_cache_size_after": cache_after,
            "message_results": message_results,
            "parse_source_counts": dict(parse_source_counts),
            "classification_counts": dict(classification_counts),
            "committed_sessions": committed_sessions,
            "manual_dispatch_enrichment": decimal_safe(dispatch_enrichment),
            "auto_advance": decimal_safe(auto_advance.model_dump()),
            "count_before": before,
            "count_after": after,
            "count_delta": count_delta(before, after),
            "sim_status": {
                "sessions": status_counts(db, BusinessSession, sim_only=True),
                "cargo": status_counts(db, Cargo, sim_only=True),
                "vehicles": status_counts(db, Vehicle, sim_only=True),
                "matches": status_counts(db, MatchRecord, sim_only=True),
                "follow_ups": status_counts(db, FollowUp, sim_only=True),
                "follow_up_types": status_counts(
                    db, FollowUp, field="follow_type", sim_only=True
                ),
            },
            "sim_session_ids": sim_session_ids(db, customers),
            "sim_match_ids": sim_match_ids(db),
            "sample_match_reads": sample_match_reads(db),
            "notice_summary": notice_summary(db),
            "dashboard_snapshot": {
                "totals": dashboard.get("totals"),
                "business": dashboard.get("business"),
                "notice_queue": dashboard.get("notice_queue"),
                "match_geo_quality": dashboard.get("match_geo_quality"),
                "match_actions": dashboard.get("match_actions"),
            },
            "alerts_snapshot": decimal_safe(alerts.model_dump()),
            "notes": [
                "DeepSeek only counts as actually triggered when parse_source contains deepseek_live.",
                "This script does not send real WeCom messages; sent/failed/manual notice states are simulated in MatchRecord.details.",
                "All inserted customers/messages/cargo/vehicles include the simulation tag for filtering.",
            ],
        }
        write_report(report)
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
        print(f"REPORT={REPORT_PATH}")
        print(f"LATEST_REPORT={LATEST_REPORT_PATH}")


def cache_size() -> int | None:
    path = Path(settings.ai_cache_path)
    if not path.exists():
        return 0
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return len(payload) if isinstance(payload, dict) else None


if __name__ == "__main__":
    main()
