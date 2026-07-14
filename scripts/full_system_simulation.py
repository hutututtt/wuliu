from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import func, select

from app.api.routes.admin_notice_helpers import build_match_notice, mark_match_notice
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
    close_match_notice_follow_ups,
    ensure_match_confirmed_follow_ups,
    mark_match_superseded,
)
from app.services.message_ingest import MessageIngestService


SIM_TAG = "SIM_FULL_FLOW_20260703"
OPEN_KFID = "wkf_sim_dispatch_001"
BASE_TIME = datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def dt(hours: float) -> datetime:
    return BASE_TIME + timedelta(hours=hours)


def money(value: float | int | None) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def create_customer(
    db,
    *,
    code: str,
    name: str,
    phone: str | None,
    customer_type: str,
    has_wecom: bool = True,
    credit_level: str = "B",
    tags: list[str] | None = None,
) -> Customer:
    customer = Customer(
        customer_type=customer_type,
        name=name,
        phone=phone,
        wecom_external_userid=f"sim_{code}" if has_wecom else None,
        wecom_open_kfid=OPEN_KFID if has_wecom else None,
        source_channel="simulation",
        credit_level=credit_level,
        tags=[SIM_TAG, *(tags or [])],
        common_routes=[],
        remark=f"{SIM_TAG} simulated customer",
    )
    db.add(customer)
    db.flush()
    return customer


def create_cargo(
    db,
    customer: Customer,
    *,
    from_city: str,
    to_city: str,
    goods_name: str,
    weight_ton: float | None,
    volume_cbm: float | None = None,
    truck_type: str | None = None,
    truck_length: str | None = None,
    load_hours: float = 24,
    status: str = "pending_match",
    remark: str = "",
) -> Cargo:
    cargo = Cargo(
        customer_id=customer.id,
        status=status,
        from_city=from_city,
        from_address=f"{from_city}模拟装货园区",
        to_city=to_city,
        to_address=f"{to_city}模拟卸货园区",
        goods_name=goods_name,
        weight_ton=money(weight_ton),
        volume_cbm=money(volume_cbm),
        truck_type_required=truck_type,
        truck_length_required=truck_length,
        load_time=dt(load_hours),
        remark=f"{SIM_TAG} {remark}".strip(),
    )
    db.add(cargo)
    db.flush()
    return cargo


def create_driver_vehicle(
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
    available_hours: float = 18,
    status: str = "available",
    credit_level: str = "B",
) -> tuple[Driver, Vehicle]:
    driver = Driver(
        customer_id=customer.id,
        driver_name=driver_name,
        phone=phone,
        credit_level=credit_level,
        remark=f"{SIM_TAG} simulated driver",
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
        current_address=f"{current_city}模拟停车点",
        target_city=target_city,
        target_address=f"{target_city}模拟回程方向",
        status=status,
        available_time=dt(available_hours),
        remark=f"{SIM_TAG} simulated vehicle",
    )
    db.add(vehicle)
    db.flush()
    return driver, vehicle


def ingest_business_messages(db) -> dict[str, Any]:
    ingest = MessageIngestService(db)
    samples = [
        (
            "msg_cargo_linfeng_1",
            "sim_msg_cargo_linfeng",
            "临汾到郑州，钢材32吨，13米高栏，明天上午装，货主电话13800010001，预算5200",
        ),
        (
            "msg_driver_linfeng_1",
            "sim_msg_driver_linfeng",
            "晋L77A88，王师傅，13米高栏，车在临汾，想去郑州，能拉33吨，电话13800020001",
        ),
        (
            "msg_cargo_missing_1",
            "sim_msg_cargo_missing",
            "有一票货从太原发上海，食品，大概8吨，车长车型还没定，电话13800010002",
        ),
        (
            "msg_driver_missing_1",
            "sim_msg_driver_missing",
            "我这边有车在太原，能去上海，司机赵师傅，电话13800020002",
        ),
    ]
    messages = []
    for external_msg_id, external_userid, content in samples:
        message = ingest.ingest_message(
            external_userid=external_userid,
            open_kfid=OPEN_KFID,
            external_msg_id=external_msg_id,
            msg_type="text",
            content=content,
            raw_payload={
                "simulation": SIM_TAG,
                "external_userid": external_userid,
                "content": content,
            },
        )
        messages.append(message)
    return {
        "messages": len(messages),
        "classifications": {
            message.external_msg_id: message.classification for message in messages
        },
    }


def commit_ready_sessions(db) -> list[dict[str, Any]]:
    service = BusinessSessionService(db)
    committed: list[dict[str, Any]] = []
    sessions = db.scalars(
        select(BusinessSession).where(BusinessSession.status == "ready").order_by(BusinessSession.id)
    ).all()
    for session in sessions:
        try:
            committed.append({"session_id": session.id, **service.commit_session(session)})
        except Exception as exc:
            committed.append({"session_id": session.id, "error": str(exc)})
    return committed


def set_notice(
    db,
    match: MatchRecord,
    target: str,
    status: str,
    *,
    error: str | None = None,
    manual: bool = False,
) -> None:
    cargo = db.get(Cargo, match.cargo_id)
    vehicle = db.get(Vehicle, match.vehicle_id)
    driver = vehicle.driver if vehicle else None
    cargo_customer = db.get(Customer, cargo.customer_id) if cargo and cargo.customer_id else None
    driver_customer = db.get(Customer, driver.customer_id) if driver and driver.customer_id else None
    content = build_match_notice(target, cargo, driver, match, cargo_customer, driver_customer)
    meta: dict[str, Any] = {}
    message_id = None
    if status == "failed":
        meta.update(
            {
                "last_error": error or "模拟：企微客户会话已过期",
                "last_error_code": "sim_wecom_failed",
                "last_failed_at": datetime.now(UTC).isoformat(),
            }
        )
    if manual:
        meta.update(
            {
                "manual": True,
                "manual_note": "模拟：电话已确认收到",
                "manual_sent_at": datetime.now(UTC).isoformat(),
            }
        )
    mark_match_notice(db, match.id, target, status, content, message_id=message_id, meta=meta)


def first_active_match_for_cargo(db, cargo_id: int) -> MatchRecord | None:
    return db.scalar(
        select(MatchRecord)
        .where(
            MatchRecord.cargo_id == cargo_id,
            MatchRecord.status.in_(["recommended", "confirmed"]),
        )
        .order_by(MatchRecord.score.desc(), MatchRecord.id.asc())
        .limit(1)
    )


def enrich_match_states(db, scenario: dict[str, Any]) -> dict[str, Any]:
    matcher = MatchingService(db)
    result = matcher.match_all()
    db.flush()

    all_matches = db.scalars(select(MatchRecord).order_by(MatchRecord.score.desc())).all()
    confirmed = first_active_match_for_cargo(db, scenario["cargo_confirm"].id)
    completed = first_active_match_for_cargo(db, scenario["cargo_complete"].id)
    failed = first_active_match_for_cargo(db, scenario["cargo_failed_notice"].id)
    manual = first_active_match_for_cargo(db, scenario["cargo_manual_notice"].id)

    if confirmed:
        confirmed.status = "confirmed"
        confirmed.confirmed_at = datetime.now(UTC).replace(tzinfo=None)
        cargo = db.get(Cargo, confirmed.cargo_id)
        vehicle = db.get(Vehicle, confirmed.vehicle_id)
        if cargo:
            cargo.status = "matched"
        if vehicle:
            vehicle.status = "on_trip"
        ensure_match_confirmed_follow_ups(db, confirmed, cargo, vehicle)
        close_match_notice_follow_ups(db, confirmed.id)

    if completed:
        completed.status = "completed"
        completed.confirmed_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=2)
        completed.closed_at = datetime.now(UTC).replace(tzinfo=None)
        cargo = db.get(Cargo, completed.cargo_id)
        vehicle = db.get(Vehicle, completed.vehicle_id)
        if cargo:
            cargo.status = "completed"
        if vehicle:
            vehicle.status = "available"
            vehicle.current_city = cargo.to_city if cargo else vehicle.current_city
            vehicle.target_city = None
        close_match_notice_follow_ups(db, completed.id)

    if failed:
        set_notice(db, failed, "cargo", "failed")
        set_notice(db, failed, "driver", "drafted")

    if manual:
        set_notice(db, manual, "cargo", "sent")
        set_notice(db, manual, "driver", "sent", manual=True)

    drafted = None
    for match in all_matches:
        if match.id in {getattr(item, "id", None) for item in [confirmed, completed, failed, manual] if item}:
            continue
        if match.status == "recommended" and float(match.score or 0) >= 70:
            cargo = db.get(Cargo, match.cargo_id)
            vehicle = db.get(Vehicle, match.vehicle_id)
            driver = vehicle.driver if vehicle else None
            customer = db.get(Customer, cargo.customer_id) if cargo and cargo.customer_id else None
            if not cargo or not vehicle or not driver or not customer:
                continue
            if not (customer.wecom_external_userid and customer.wecom_open_kfid):
                continue
            set_notice(db, match, "cargo", "drafted")
            drafted = match
            break

    if confirmed:
        for conflict in db.scalars(
            select(MatchRecord).where(
                MatchRecord.id != confirmed.id,
                MatchRecord.status == "recommended",
                (MatchRecord.cargo_id == confirmed.cargo_id)
                | (MatchRecord.vehicle_id == confirmed.vehicle_id),
            )
        ).all():
            mark_match_superseded(conflict, f"模拟：已由匹配#{confirmed.id}确认")

    db.commit()
    return {
        "match_all": result,
        "picked": {
            "confirmed": confirmed.id if confirmed else None,
            "completed": completed.id if completed else None,
            "failed_notice": failed.id if failed else None,
            "manual_notice": manual.id if manual else None,
            "drafted_notice": drafted.id if drafted else None,
        },
    }


def create_direct_scenarios(db) -> dict[str, Any]:
    customers = {
        "cargo_linfeng": create_customer(
            db,
            code="cargo_linfeng",
            name="临汾钢材货主刘总",
            phone="13800010011",
            customer_type="cargo_owner",
            credit_level="A",
            tags=["trusted"],
        ),
        "cargo_taiyuan": create_customer(
            db,
            code="cargo_taiyuan",
            name="太原食品货主张总",
            phone="13800010012",
            customer_type="cargo_owner",
            credit_level="B",
        ),
        "cargo_blocked": create_customer(
            db,
            code="cargo_blocked",
            name="郑州设备货主未加企微",
            phone="13800010013",
            customer_type="cargo_owner",
            has_wecom=False,
            credit_level="B",
        ),
        "cargo_confirm": create_customer(
            db,
            code="cargo_confirm",
            name="济南日化货主王总",
            phone="13800010014",
            customer_type="cargo_owner",
            credit_level="A",
        ),
        "cargo_complete": create_customer(
            db,
            code="cargo_complete",
            name="杭州家电货主陈总",
            phone="13800010015",
            customer_type="cargo_owner",
            credit_level="A",
        ),
        "cargo_failed_notice": create_customer(
            db,
            code="cargo_failed_notice",
            name="南京建材货主周总",
            phone="13800010016",
            customer_type="cargo_owner",
            credit_level="B",
        ),
        "cargo_manual_notice": create_customer(
            db,
            code="cargo_manual_notice",
            name="成都饮料货主何总",
            phone="13800010017",
            customer_type="cargo_owner",
            credit_level="A",
        ),
    }
    driver_customers = {
        "driver_linfeng": create_customer(
            db,
            code="driver_linfeng",
            name="王师傅企微",
            phone="13800020011",
            customer_type="driver",
            credit_level="A",
            tags=["trusted"],
        ),
        "driver_taiyuan": create_customer(
            db,
            code="driver_taiyuan",
            name="赵师傅企微",
            phone="13800020012",
            customer_type="driver",
            credit_level="B",
        ),
        "driver_zhengzhou": create_customer(
            db,
            code="driver_zhengzhou",
            name="李师傅企微",
            phone="13800020013",
            customer_type="driver",
            credit_level="B",
        ),
        "driver_jinan": create_customer(
            db,
            code="driver_jinan",
            name="孙师傅企微",
            phone="13800020014",
            customer_type="driver",
            credit_level="A",
        ),
        "driver_hangzhou": create_customer(
            db,
            code="driver_hangzhou",
            name="陈师傅企微",
            phone="13800020015",
            customer_type="driver",
            credit_level="A",
        ),
        "driver_nanjing": create_customer(
            db,
            code="driver_nanjing",
            name="钱师傅企微",
            phone="13800020016",
            customer_type="driver",
            credit_level="B",
        ),
        "driver_chengdu": create_customer(
            db,
            code="driver_chengdu",
            name="何师傅企微",
            phone="13800020017",
            customer_type="driver",
            credit_level="A",
        ),
        "driver_risk": create_customer(
            db,
            code="driver_risk",
            name="风险司机企微",
            phone="13800020018",
            customer_type="driver",
            credit_level="C",
            tags=["risk"],
        ),
    }

    scenario = {
        "cargo_linfeng": create_cargo(
            db,
            customers["cargo_linfeng"],
            from_city="临汾",
            to_city="郑州",
            goods_name="钢材",
            weight_ton=32,
            truck_type="高栏",
            truck_length="13米",
            load_hours=20,
        ),
        "cargo_taiyuan": create_cargo(
            db,
            customers["cargo_taiyuan"],
            from_city="太原",
            to_city="上海",
            goods_name="冷链食品",
            weight_ton=8,
            volume_cbm=35,
            truck_type="冷藏",
            truck_length="9.6米",
            load_hours=26,
        ),
        "cargo_blocked": create_cargo(
            db,
            customers["cargo_blocked"],
            from_city="郑州",
            to_city="西安",
            goods_name="机械设备",
            weight_ton=18,
            truck_type="平板",
            truck_length="13米",
            load_hours=30,
            remark="货主缺企微身份，用于通知受限",
        ),
        "cargo_confirm": create_cargo(
            db,
            customers["cargo_confirm"],
            from_city="济南",
            to_city="青岛",
            goods_name="日化用品",
            weight_ton=12,
            truck_type="厢车",
            truck_length="9.6米",
            load_hours=12,
        ),
        "cargo_complete": create_cargo(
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
        "cargo_failed_notice": create_cargo(
            db,
            customers["cargo_failed_notice"],
            from_city="南京",
            to_city="合肥",
            goods_name="建材",
            weight_ton=20,
            truck_type="高栏",
            truck_length="13米",
            load_hours=18,
        ),
        "cargo_manual_notice": create_cargo(
            db,
            customers["cargo_manual_notice"],
            from_city="成都",
            to_city="重庆",
            goods_name="饮料",
            weight_ton=15,
            truck_type="厢车",
            truck_length="9.6米",
            load_hours=22,
        ),
    }

    create_driver_vehicle(
        db,
        driver_customers["driver_linfeng"],
        driver_name="王师傅",
        phone="13800020011",
        plate_number="晋L77A88",
        truck_type="高栏",
        truck_length="13米",
        capacity_ton=33,
        current_city="临汾",
        target_city="郑州",
        available_hours=16,
        credit_level="A",
    )
    create_driver_vehicle(
        db,
        driver_customers["driver_taiyuan"],
        driver_name="赵师傅",
        phone="13800020012",
        plate_number="晋A33B22",
        truck_type="冷藏",
        truck_length="9.6米",
        capacity_ton=10,
        current_city="太原",
        target_city="上海",
        available_hours=21,
    )
    create_driver_vehicle(
        db,
        driver_customers["driver_zhengzhou"],
        driver_name="李师傅",
        phone="13800020013",
        plate_number="豫A56P88",
        truck_type="平板",
        truck_length="13米",
        capacity_ton=25,
        current_city="郑州",
        target_city="西安",
        available_hours=24,
    )
    create_driver_vehicle(
        db,
        driver_customers["driver_jinan"],
        driver_name="孙师傅",
        phone="13800020014",
        plate_number="鲁A88S66",
        truck_type="厢车",
        truck_length="9.6米",
        capacity_ton=15,
        current_city="济南",
        target_city="青岛",
        available_hours=11,
    )
    create_driver_vehicle(
        db,
        driver_customers["driver_hangzhou"],
        driver_name="陈师傅",
        phone="13800020015",
        plate_number="浙A19C80",
        truck_type="厢车",
        truck_length="9.6米",
        capacity_ton=12,
        current_city="杭州",
        target_city="宁波",
        available_hours=-5,
    )
    create_driver_vehicle(
        db,
        driver_customers["driver_nanjing"],
        driver_name="钱师傅",
        phone="13800020016",
        plate_number="苏A45N66",
        truck_type="高栏",
        truck_length="13米",
        capacity_ton=25,
        current_city="南京",
        target_city="合肥",
        available_hours=16,
    )
    create_driver_vehicle(
        db,
        driver_customers["driver_chengdu"],
        driver_name="何师傅",
        phone="13800020017",
        plate_number="川A78H33",
        truck_type="厢车",
        truck_length="9.6米",
        capacity_ton=18,
        current_city="成都",
        target_city="重庆",
        available_hours=20,
    )
    create_driver_vehicle(
        db,
        driver_customers["driver_risk"],
        driver_name="风险司机",
        phone="13800020018",
        plate_number="豫C00RISK",
        truck_type="高栏",
        truck_length="13米",
        capacity_ton=30,
        current_city="临汾",
        target_city="郑州",
        available_hours=17,
        credit_level="C",
    )

    db.commit()
    return scenario


def create_manual_followups(db, scenario: dict[str, Any]) -> None:
    customers = db.scalars(select(Customer).where(Customer.name.like("%模拟%"))).all()
    if customers:
        db.add(
            FollowUp(
                customer_id=customers[0].id,
                status="open",
                follow_type="manual",
                title="模拟人工复核：客户临时改装货时间",
                content=f"{SIM_TAG}\n客户说装货时间可能提前，需要调度确认。",
                due_at=dt(3),
            )
        )
    blocked_cargo = scenario["cargo_blocked"]
    db.add(
        FollowUp(
            customer_id=blocked_cargo.customer_id,
            status="open",
            follow_type="notice_blocked",
            title="模拟通知受限：货主缺企微身份",
            content=f"match:simulation:cargo:notice_blocked\n{SIM_TAG}\n先补客户企微身份或改走人工通知。",
            due_at=dt(1),
        )
    )


def add_operation_log(db, action: str, entity_type: str, entity_id: int | None, summary: str) -> None:
    db.add(
        OperationLog(
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            summary=summary,
            changes={"simulation": SIM_TAG},
        )
    )


def table_counts(db) -> dict[str, int]:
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


def status_counts(db, model, field: str = "status") -> dict[str, int]:
    column = getattr(model, field)
    rows = db.execute(select(column, func.count()).group_by(column)).all()
    return {str(key): int(count) for key, count in rows}


def write_report(report: dict[str, Any]) -> Path:
    path = Path("data/full_system_simulation_report.json")
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    return path


def main() -> None:
    init_db()
    with SessionLocal() as db:
        message_result = ingest_business_messages(db)
        committed_sessions = commit_ready_sessions(db)
        scenario = create_direct_scenarios(db)
        match_result = enrich_match_states(db, scenario)
        create_manual_followups(db, scenario)
        add_operation_log(db, "simulate", "system", None, "全链路模拟数据已生成")
        db.commit()

        report = {
            "tag": SIM_TAG,
            "generated_at": datetime.now(UTC).isoformat(),
            "message_ingest": message_result,
            "committed_sessions": committed_sessions,
            "matching": match_result,
            "counts": table_counts(db),
            "status": {
                "cargo": status_counts(db, Cargo),
                "vehicles": status_counts(db, Vehicle),
                "matches": status_counts(db, MatchRecord),
                "follow_ups": status_counts(db, FollowUp),
            },
            "follow_up_types": status_counts(db, FollowUp, "follow_type"),
        }
        path = write_report(report)
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
        print(f"REPORT={path}")


if __name__ == "__main__":
    main()
