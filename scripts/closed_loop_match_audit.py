from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("APP_ENV", "local")
os.environ.setdefault("AI_PROVIDER", "mock")
os.environ.setdefault("AI_API_KEY", "")
os.environ.setdefault("AI_CACHE_ENABLED", "false")
os.environ.setdefault("LOCAL_FILTER_ENABLED", "false")

from app.api.routes.admin import _match_read  # noqa: E402
from app.api.routes.admin_readers import message_read  # noqa: E402
from app.db.session import SessionLocal, engine, init_db  # noqa: E402
from app.models import Cargo, Customer, Driver, MatchRecord, Message, Vehicle  # noqa: E402
from app.services.business_session_service import BusinessSessionService  # noqa: E402
from app.services.contextual_understanding import ContextualUnderstandingService  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.services.matching_service import MatchingService  # noqa: E402
from app.services.message_ingest import MessageIngestService  # noqa: E402


RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")


def _json_default(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, set):
        return sorted(value)
    return str(value)


def _compact(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [_compact(item) for item in value]
    if isinstance(value, dict):
        return {key: _compact(item) for key, item in value.items()}
    return value


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass
class ScenarioResult:
    scenario_id: str
    category: str
    title: str
    messages: list[str]
    checks: list[Check] = field(default_factory=list)
    snapshots: dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return all(check.passed for check in self.checks)

    def add(self, name: str, passed: bool, detail: str = "", **evidence: Any) -> None:
        self.checks.append(Check(name=name, passed=passed, detail=detail, evidence=evidence))


class AuditRunner:
    def __init__(self, *, ai_failure: bool = False) -> None:
        self.ai_failure = ai_failure
        self.db = SessionLocal()
        self.results: list[ScenarioResult] = []
        self.now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)

    def close(self) -> None:
        self.db.close()

    def customer(self, key: str, name: str, phone: str | None = None) -> Customer:
        external_userid = f"audit_{RUN_ID}_{key}"
        customer = self.db.query(Customer).filter_by(wecom_external_userid=external_userid).one_or_none()
        if customer:
            return customer
        customer = Customer(
            customer_type="unknown",
            name=name,
            phone=phone,
            wecom_external_userid=external_userid,
            wecom_open_kfid="audit_kf",
            source_channel="closed_loop_audit",
        )
        self.db.add(customer)
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def ingest(self, customer: Customer, text: str, *, msg_key: str) -> Message:
        external_msg_id = f"{RUN_ID}_{msg_key}"
        message = MessageIngestService(self.db).ingest_message(
            external_userid=customer.wecom_external_userid,
            open_kfid="audit_kf",
            external_msg_id=external_msg_id,
            msg_type="text",
            content=text,
            raw_payload={"audit_run_id": RUN_ID, "msg_key": msg_key, "content": text},
        )
        self.db.expire_all()
        return self.db.get(Message, message.id)

    def ingest_with_ai_failure(self, customer: Customer, text: str, *, msg_key: str) -> Message:
        external_msg_id = f"{RUN_ID}_{msg_key}"
        original_call = ContextualUnderstandingService._call_ai
        original_provider = settings.ai_provider
        original_key = settings.ai_api_key
        settings.ai_provider = "deepseek"
        settings.ai_api_key = "closed-loop-dummy-key"

        def failing_call(_self: ContextualUnderstandingService, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
            raise ValueError("closed-loop forced AI failure")

        ContextualUnderstandingService._call_ai = failing_call
        try:
            return MessageIngestService(self.db).ingest_message(
                external_userid=customer.wecom_external_userid,
                open_kfid="audit_kf",
                external_msg_id=external_msg_id,
                msg_type="text",
                content=text,
                raw_payload={
                    "audit_run_id": RUN_ID,
                    "msg_key": msg_key,
                    "content": text,
                    "forced_ai_failure": True,
                },
            )
        finally:
            ContextualUnderstandingService._call_ai = original_call
            settings.ai_provider = original_provider
            settings.ai_api_key = original_key

    def cargo_for_customer(self, customer: Customer, *, newest: bool = True) -> Cargo | None:
        query = self.db.query(Cargo).filter(Cargo.customer_id == customer.id)
        query = query.order_by(Cargo.id.desc() if newest else Cargo.id.asc())
        return query.first()

    def cargos_for_customer(self, customer: Customer) -> list[Cargo]:
        return list(self.db.query(Cargo).filter(Cargo.customer_id == customer.id).order_by(Cargo.id.asc()))

    def driver_for_customer(self, customer: Customer, *, newest: bool = True) -> Driver | None:
        query = self.db.query(Driver).filter(Driver.customer_id == customer.id)
        query = query.order_by(Driver.id.desc() if newest else Driver.id.asc())
        return query.first()

    def drivers_for_customer(self, customer: Customer) -> list[Driver]:
        return list(self.db.query(Driver).filter(Driver.customer_id == customer.id).order_by(Driver.id.asc()))

    def vehicles_for_customer(self, customer: Customer) -> list[Vehicle]:
        return list(
            self.db.query(Vehicle)
            .join(Driver)
            .filter(Driver.customer_id == customer.id)
            .order_by(Vehicle.id.asc())
        )

    def matches_for(
        self,
        *,
        cargo: Cargo | None = None,
        vehicle: Vehicle | None = None,
        statuses: set[str] | None = None,
    ) -> list[MatchRecord]:
        query = self.db.query(MatchRecord)
        if cargo:
            query = query.filter(MatchRecord.cargo_id == cargo.id)
        if vehicle:
            query = query.filter(MatchRecord.vehicle_id == vehicle.id)
        if statuses:
            query = query.filter(MatchRecord.status.in_(statuses))
        return list(query.order_by(MatchRecord.id.asc()))

    def run_matching(self) -> dict[str, int]:
        result = MatchingService(self.db).match_all()
        self.db.expire_all()
        return result

    def message_card(self, message: Message) -> dict[str, Any]:
        return message_read(self.db, message).model_dump()

    def match_card(self, match: MatchRecord) -> dict[str, Any]:
        return _match_read(self.db, match, sync_notice_follow_ups=False).model_dump()

    def add_common_snapshots(
        self,
        result: ScenarioResult,
        *,
        messages: list[Message] | None = None,
        cargos: list[Cargo] | None = None,
        vehicles: list[Vehicle] | None = None,
        matches: list[MatchRecord] | None = None,
    ) -> None:
        if messages:
            result.snapshots["message_cards"] = [
                _compact(self.message_card(message)) for message in messages
            ]
        if cargos:
            result.snapshots["cargo"] = [_compact(cargo_snapshot(cargo)) for cargo in cargos]
        if vehicles:
            result.snapshots["vehicles"] = [_compact(vehicle_snapshot(vehicle)) for vehicle in vehicles]
        if matches:
            result.snapshots["matches"] = [
                _compact(self.match_card(match)) for match in matches
            ]

    def scenario(self, scenario_id: str, category: str, title: str, messages: list[str]) -> ScenarioResult:
        return ScenarioResult(
            scenario_id=scenario_id,
            category=category,
            title=title,
            messages=messages,
        )

    def finish(self, result: ScenarioResult) -> None:
        self.results.append(result)

    def seed_cargo(
        self,
        customer: Customer,
        *,
        from_city: str,
        to_city: str,
        goods_name: str,
        weight_ton: float,
        truck_type_required: str,
        truck_length_required: str,
        load_time: datetime | None = None,
        from_address: str | None = None,
        to_address: str | None = None,
    ) -> Cargo:
        cargo = Cargo(
            customer_id=customer.id,
            status="pending_match",
            from_city=from_city,
            from_address=from_address,
            to_city=to_city,
            to_address=to_address,
            goods_name=goods_name,
            weight_ton=weight_ton,
            truck_type_required=truck_type_required,
            truck_length_required=truck_length_required,
            load_time=load_time or self.now + timedelta(days=1),
            remark=f"closed_loop_seed:{RUN_ID}",
        )
        self.db.add(cargo)
        self.db.commit()
        self.db.refresh(cargo)
        return cargo

    def seed_vehicle(
        self,
        customer: Customer,
        *,
        current_city: str,
        target_city: str,
        truck_type: str,
        truck_length: str,
        capacity_ton: float,
        plate_number: str,
        available_time: datetime | None = None,
        current_address: str | None = None,
        target_address: str | None = None,
    ) -> Vehicle:
        driver = Driver(
            customer_id=customer.id,
            phone=customer.phone,
            driver_name=customer.name,
            remark=f"closed_loop_seed:{RUN_ID}",
        )
        self.db.add(driver)
        self.db.flush()
        vehicle = Vehicle(
            driver_id=driver.id,
            status="available",
            current_city=current_city,
            current_address=current_address,
            target_city=target_city,
            target_address=target_address,
            truck_type=truck_type,
            truck_length=truck_length,
            capacity_ton=capacity_ton,
            plate_number=plate_number,
            available_time=available_time or self.now + timedelta(days=1),
            remark=f"closed_loop_seed:{RUN_ID}",
        )
        self.db.add(vehicle)
        self.db.commit()
        self.db.refresh(vehicle)
        return vehicle


def cargo_snapshot(cargo: Cargo) -> dict[str, Any]:
    return {
        "id": cargo.id,
        "customer_id": cargo.customer_id,
        "status": cargo.status,
        "from_city": cargo.from_city,
        "from_address": cargo.from_address,
        "to_city": cargo.to_city,
        "to_address": cargo.to_address,
        "goods_name": cargo.goods_name,
        "weight_ton": cargo.weight_ton,
        "truck_type_required": cargo.truck_type_required,
        "truck_length_required": cargo.truck_length_required,
        "load_time": cargo.load_time,
    }


def vehicle_snapshot(vehicle: Vehicle) -> dict[str, Any]:
    return {
        "id": vehicle.id,
        "driver_id": vehicle.driver_id,
        "customer_id": vehicle.driver.customer_id if vehicle.driver else None,
        "status": vehicle.status,
        "plate_number": vehicle.plate_number,
        "truck_type": vehicle.truck_type,
        "truck_length": vehicle.truck_length,
        "capacity_ton": vehicle.capacity_ton,
        "current_city": vehicle.current_city,
        "current_address": vehicle.current_address,
        "target_city": vehicle.target_city,
        "target_address": vehicle.target_address,
        "available_time": vehicle.available_time,
    }


def assert_field(result: ScenarioResult, name: str, obj: Any, attr: str, expected: Any) -> None:
    actual = getattr(obj, attr, None) if obj is not None else None
    result.add(
        name,
        normalize(actual) == normalize(expected),
        f"{attr}: expected {expected!r}, got {actual!r}",
        expected=expected,
        actual=actual,
    )


def assert_contains(result: ScenarioResult, name: str, value: Any, expected: str) -> None:
    text = "" if value is None else str(value)
    result.add(name, expected in text, f"expected {expected!r} in {text!r}", value=text)


def normalize(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, int):
        return float(value)
    if value is None:
        return None
    return str(value)


def has_message_card_entity(message_card: dict[str, Any], entity_type: str, entity_id: int | None = None) -> bool:
    records = message_card.get("business_records") or []
    for record in records:
        if record.get("entity_type") != entity_type:
            continue
        if entity_id is not None and record.get("entity_id") != entity_id:
            continue
        return True
    return False


def active_matches(matches: list[MatchRecord]) -> list[MatchRecord]:
    return [match for match in matches if match.status in {"recommended", "confirmed"}]


def scenario_cargo_new_and_match(runner: AuditRunner) -> None:
    messages = [
        "老板帮我看下，临汾建龙厂里明早装，发郑州经开区，钢卷18吨，9米6高栏，别太晚。"
    ]
    result = runner.scenario("cargo_new_match", "货源", "新建货源并货源找车源", messages)
    cargo_owner = runner.customer("cargo_new_owner", "货主-临汾郑州")
    driver_owner = runner.customer("cargo_new_driver", "司机-临汾郑州", "13800000001")
    seeded_vehicle = runner.seed_vehicle(
        driver_owner,
        current_city="临汾",
        current_address="临汾建龙",
        target_city="郑州",
        target_address="郑州经开区",
        truck_type="高栏",
        truck_length="9.6米",
        capacity_ton=30,
        plate_number="晋A12345",
        available_time=runner.now + timedelta(days=1),
    )
    message = runner.ingest(cargo_owner, messages[0], msg_key="cargo_new_match_1")
    cargo = runner.cargo_for_customer(cargo_owner)
    matches = runner.matches_for(cargo=cargo, vehicle=seeded_vehicle) if cargo else []
    card = runner.message_card(message)
    result.add("消息解析为货源", message.classification == "cargo", evidence=message.parsed_result)
    result.add("消息底部卡片绑定货源", has_message_card_entity(card, "cargo", cargo.id if cargo else None), card=card)
    assert_field(result, "货源装货地", cargo, "from_city", "临汾")
    assert_field(result, "货源卸货地", cargo, "to_city", "郑州")
    assert_field(result, "货源车型", cargo, "truck_type_required", "高栏")
    assert_field(result, "货源车长", cargo, "truck_length_required", "9.6米")
    result.add("货源匹配到可用车", bool(active_matches(matches)), matches=[m.id for m in matches], statuses=[m.status for m in matches])
    if matches:
        match = matches[-1]
        result.add("匹配路线/车型/车长/载重均非硬拦截", not ((match.details or {}).get("recommendation_gates") or {}).get("hard_block"), details=match.details)
    runner.add_common_snapshots(result, messages=[message], cargos=[cargo] if cargo else [], vehicles=[seeded_vehicle], matches=matches)
    runner.finish(result)


def scenario_cargo_update_destination_context(runner: AuditRunner) -> None:
    messages = [
        "建龙这票先登记下，明天一早装废铁渣，9米6高栏，28吨，卸郑州。",
        "刚问了，建龙改周口，别按郑州发了。",
    ]
    result = runner.scenario("cargo_update_jianlong_zhoukou", "货源", "上下文修改卸货地：建龙改周口", messages)
    cargo_owner = runner.customer("cargo_update_owner", "货主-建龙改周口")
    old_driver = runner.customer("cargo_update_old_driver", "司机-去郑州", "13800000002")
    new_driver = runner.customer("cargo_update_new_driver", "司机-去周口", "13800000003")
    old_vehicle = runner.seed_vehicle(
        old_driver,
        current_city="临汾",
        target_city="郑州",
        truck_type="高栏",
        truck_length="9.6米",
        capacity_ton=35,
        plate_number="晋B12345",
        available_time=runner.now + timedelta(days=1),
    )
    new_vehicle = runner.seed_vehicle(
        new_driver,
        current_city="临汾",
        target_city="周口",
        truck_type="高栏",
        truck_length="9.6米",
        capacity_ton=35,
        plate_number="晋B54321",
        available_time=runner.now + timedelta(days=1),
    )
    first = runner.ingest(cargo_owner, messages[0], msg_key="cargo_update_1")
    cargo = runner.cargo_for_customer(cargo_owner)
    before_matches = runner.matches_for(cargo=cargo) if cargo else []
    second = runner.ingest(cargo_owner, messages[1], msg_key="cargo_update_2")
    runner.db.expire_all()
    cargo = runner.cargo_for_customer(cargo_owner)
    after_matches = runner.matches_for(cargo=cargo) if cargo else []
    second_card = runner.message_card(second)
    active_vehicle_ids = {match.vehicle_id for match in active_matches(after_matches)}
    result.add("第一条建档", first.classification == "cargo" and cargo is not None, evidence=first.parsed_result)
    result.add("第二条识别为上下文更新", second.classification == "update", evidence=second.parsed_result, meta=second.parsing_meta)
    assert_field(result, "货源详情卸货地已变更", cargo, "to_city", "周口")
    result.add("修改消息底部卡片指向同一货源", has_message_card_entity(second_card, "cargo", cargo.id if cargo else None), card=second_card)
    result.add("修改后匹配推荐包含周口方向车", new_vehicle.id in active_vehicle_ids, active_vehicle_ids=list(active_vehicle_ids), new_vehicle_id=new_vehicle.id)
    new_match = next((match for match in active_matches(after_matches) if match.vehicle_id == new_vehicle.id), None)
    old_match = next((match for match in active_matches(after_matches) if match.vehicle_id == old_vehicle.id), None)
    result.add(
        "修改后周口方向优于郑州方向候选",
        bool(new_match and (not old_match or float(new_match.score) >= float(old_match.score))),
        active_vehicle_ids=list(active_vehicle_ids),
        new_score=float(new_match.score) if new_match else None,
        old_score=float(old_match.score) if old_match else None,
    )
    runner.add_common_snapshots(
        result,
        messages=[first, second],
        cargos=[cargo] if cargo else [],
        vehicles=[old_vehicle, new_vehicle],
        matches=[*before_matches, *after_matches],
    )
    runner.finish(result)


def scenario_cargo_update_weight_type_length(runner: AuditRunner) -> None:
    messages = [
        "郑州北三环这边一票水泥，去合肥肥东，明天下午装，20吨，6米8厢车。",
        "吨位改成12吨，车型也换高栏，车长要9米6。",
    ]
    result = runner.scenario("cargo_update_specs", "货源", "修改吨位/车型/车长", messages)
    cargo_owner = runner.customer("cargo_specs_owner", "货主-改规格")
    driver = runner.customer("cargo_specs_driver", "司机-规格匹配", "13800000004")
    vehicle = runner.seed_vehicle(
        driver,
        current_city="郑州",
        target_city="合肥",
        truck_type="高栏",
        truck_length="9.6米",
        capacity_ton=20,
        plate_number="豫A12345",
        available_time=runner.now + timedelta(days=1, hours=6),
    )
    first = runner.ingest(cargo_owner, messages[0], msg_key="cargo_specs_1")
    second = runner.ingest(cargo_owner, messages[1], msg_key="cargo_specs_2")
    cargo = runner.cargo_for_customer(cargo_owner)
    matches = runner.matches_for(cargo=cargo, vehicle=vehicle) if cargo else []
    result.add("规格修改消息识别为更新", second.classification == "update", evidence=second.parsed_result)
    assert_field(result, "吨位已更新", cargo, "weight_ton", 12.0)
    assert_field(result, "车型已更新", cargo, "truck_type_required", "高栏")
    assert_field(result, "车长已更新", cargo, "truck_length_required", "9.6米")
    result.add("规格修改后重新匹配到新规格车辆", bool(active_matches(matches)), matches=[m.id for m in matches], statuses=[m.status for m in matches])
    runner.add_common_snapshots(result, messages=[first, second], cargos=[cargo] if cargo else [], vehicles=[vehicle], matches=matches)
    runner.finish(result)


def scenario_cargo_cancel(runner: AuditRunner) -> None:
    messages = [
        "临汾到郑州，钢材20吨，明天装，9米6高栏，先挂上。",
        "这票先不发了，客户那边取消。",
    ]
    result = runner.scenario("cargo_cancel", "货源", "取消货源并关闭匹配", messages)
    cargo_owner = runner.customer("cargo_cancel_owner", "货主-取消")
    driver = runner.customer("cargo_cancel_driver", "司机-取消匹配", "13800000005")
    vehicle = runner.seed_vehicle(
        driver,
        current_city="临汾",
        target_city="郑州",
        truck_type="高栏",
        truck_length="9.6米",
        capacity_ton=30,
        plate_number="晋C12345",
        available_time=runner.now + timedelta(days=1),
    )
    first = runner.ingest(cargo_owner, messages[0], msg_key="cargo_cancel_1")
    cargo = runner.cargo_for_customer(cargo_owner)
    before_matches = runner.matches_for(cargo=cargo, vehicle=vehicle) if cargo else []
    second = runner.ingest(cargo_owner, messages[1], msg_key="cargo_cancel_2")
    runner.db.expire_all()
    cargo = runner.cargo_for_customer(cargo_owner)
    after_matches = runner.matches_for(cargo=cargo, vehicle=vehicle) if cargo else []
    result.add("取消消息识别为取消", second.classification == "cancel", evidence=second.parsed_result)
    assert_field(result, "货源状态已取消", cargo, "status", "cancelled")
    result.add("取消后无活跃匹配", not active_matches(after_matches), before=[m.status for m in before_matches], after=[m.status for m in after_matches])
    runner.add_common_snapshots(result, messages=[first, second], cargos=[cargo] if cargo else [], vehicles=[vehicle], matches=[*before_matches, *after_matches])
    runner.finish(result)


def scenario_cargo_batch(runner: AuditRunner) -> None:
    messages = [
        "姐，今天手上两票一起看下：\n临汾建龙-郑州经开 钢卷18吨 9.6高栏 明早装\n侯马货场-西安临潼 水泥12吨 6.8厢车 后天装\n电话还是13800000006"
    ]
    result = runner.scenario("cargo_batch_two", "货源", "一句话多票货", messages)
    customer = runner.customer("cargo_batch_owner", "货主-多票")
    message = runner.ingest(customer, messages[0], msg_key="cargo_batch_1")
    cargos = runner.cargos_for_customer(customer)
    card = runner.message_card(message)
    result.add("批量消息识别为多票", bool((message.parsed_result or {}).get("batch_items")) and len((message.parsed_result or {}).get("batch_items") or []) >= 2, evidence=message.parsed_result)
    result.add("落出两条货源", len(cargos) == 2, cargo_ids=[cargo.id for cargo in cargos])
    result.add("消息底部卡片显示两条业务记录", len(card.get("business_records") or []) == 2, card=card)
    routes = {(cargo.from_city, cargo.to_city) for cargo in cargos}
    result.add("两票路线分别保留", ("临汾", "郑州") in routes and ("侯马", "西安") in routes, routes=list(routes))
    runner.add_common_snapshots(result, messages=[message], cargos=cargos)
    runner.finish(result)


def scenario_cargo_incomplete(runner: AuditRunner) -> None:
    messages = ["青岛黄岛那片有点设备要发，车别太小，具体几点装我再问。"]
    result = runner.scenario("cargo_incomplete_pending", "货源", "信息不完整但建待完善卡片", messages)
    customer = runner.customer("cargo_incomplete_owner", "货主-待完善")
    message = runner.ingest(customer, messages[0], msg_key="cargo_incomplete_1")
    cargo = runner.cargo_for_customer(customer)
    card = runner.message_card(message)
    result.add("模糊不完整消息仍识别为货源", message.classification == "cargo", evidence=message.parsed_result, meta=message.parsing_meta)
    result.add("创建待完善货源", cargo is not None and cargo.status == "collecting", cargo=cargo_snapshot(cargo) if cargo else None)
    result.add("消息底部卡片显示货源", has_message_card_entity(card, "cargo", cargo.id if cargo else None), card=card)
    result.add("待完善卡片包含缺失追问", bool((card.get("business_records") or [{}])[0].get("details") if card.get("business_records") else []), card=card)
    runner.add_common_snapshots(result, messages=[message], cargos=[cargo] if cargo else [])
    runner.finish(result)


def scenario_fuzzy_regions(runner: AuditRunner) -> None:
    examples = [
        ("fuzzy_husuhang", "郑州周边有货，往沪苏杭方向，普货10吨，6米8厢车，明天装。", "沪苏杭"),
        ("fuzzy_jzh", "临汾出一票钢材，江浙沪都能卸，25吨，9米6高栏，明早。", "江浙沪"),
        ("fuzzy_zhengzhou_around", "周口有车，9米6高栏，载重30吨，郑州周边都能跑，今天空。", "郑州周边"),
        ("fuzzy_zhoukou_county", "郑州装建材，卸周口下面县里，13吨，6米8高栏，明天下午。", "周口下面县里"),
        ("fuzzy_huangdao", "济南到青岛黄岛那片，设备8吨，4米2厢车，今天下午。", "青岛黄岛那片"),
        ("fuzzy_hefei_park", "南京发一票去合肥哪个园区，普货6吨，4米2厢车，后天装。", "合肥哪个园区"),
    ]
    messages = [text for _, text, _ in examples]
    result = runner.scenario("fuzzy_regions", "货源/车源", "地区模糊表达解析", messages)
    created_messages: list[Message] = []
    cargos: list[Cargo] = []
    vehicles: list[Vehicle] = []
    for key, text, expected_fragment in examples:
        customer = runner.customer(key, f"客户-{key}")
        message = runner.ingest(customer, text, msg_key=key)
        created_messages.append(message)
        card = runner.message_card(message)
        entity_text = json.dumps(card.get("business_records") or [], ensure_ascii=False)
        parsed_text = json.dumps(message.parsed_result or {}, ensure_ascii=False)
        result.add(
            f"{expected_fragment} 被保留在解析或卡片里",
            expected_fragment in entity_text or expected_fragment in parsed_text,
            parsed=message.parsed_result,
            card=card,
        )
        if message.classification == "driver":
            vehicles.extend(runner.vehicles_for_customer(customer))
        else:
            cargos.extend(runner.cargos_for_customer(customer))
    runner.add_common_snapshots(result, messages=created_messages, cargos=cargos, vehicles=vehicles)
    runner.finish(result)


def scenario_abnormal_combinations(runner: AuditRunner) -> None:
    examples = [
        ("abnormal_42_30", "郑州到合肥，饮料30吨，4米2厢车，明天上午装。", "4.2米", 30),
        ("abnormal_68_35", "临汾发西安，钢材35吨，6米8高栏，今天夜里能装。", "6.8米", 35),
        ("abnormal_96_60", "太原到郑州，卷板60吨，9米6高栏，后天装。", "9.6米", 60),
    ]
    result = runner.scenario("abnormal_cargo_capacity", "货源", "异常车长吨位组合不强匹配", [item[1] for item in examples])
    messages: list[Message] = []
    cargos: list[Cargo] = []
    all_matches: list[MatchRecord] = []
    for key, text, length, weight in examples:
        customer = runner.customer(key, f"货主-{key}")
        poor_driver = runner.customer(f"{key}_driver", f"司机-{key}")
        vehicle = runner.seed_vehicle(
            poor_driver,
            current_city="郑州" if "郑州" in text else "临汾",
            target_city="合肥" if "合肥" in text else "郑州",
            truck_type="厢车" if "厢" in text else "高栏",
            truck_length=length,
            capacity_ton=min(weight - 5, weight / 2),
            plate_number=f"豫D{len(key):05d}",
            available_time=runner.now + timedelta(days=1),
        )
        message = runner.ingest(customer, text, msg_key=key)
        cargo = runner.cargo_for_customer(customer)
        matches = runner.matches_for(cargo=cargo, vehicle=vehicle) if cargo else []
        messages.append(message)
        if cargo:
            cargos.append(cargo)
        all_matches.extend(matches)
        result.add(
            f"{length}拉{weight}吨进入解析元数据待复核或匹配硬拦截",
            (
                (message.parsing_meta or {}).get("ai_enrichment_needed")
                or not active_matches(matches)
                or any(((match.details or {}).get("recommendation_gates") or {}).get("hard_block") for match in matches)
            ),
            meta=message.parsing_meta,
            parsed=message.parsed_result,
            match_statuses=[match.status for match in matches],
            gates=[(match.details or {}).get("recommendation_gates") for match in matches],
        )
    runner.add_common_snapshots(result, messages=messages, cargos=cargos, matches=all_matches)
    runner.finish(result)


def scenario_driver_new_and_match(runner: AuditRunner) -> None:
    messages = ["师傅刚卸完在临汾建龙门口，晋D66666，9米6高栏，能装30吨，想去郑州方向，明早能装。"]
    result = runner.scenario("driver_new_match", "车源", "新建车源并车源找货源", messages)
    cargo_owner = runner.customer("driver_new_cargo_owner", "货主-等车")
    cargo = runner.seed_cargo(
        cargo_owner,
        from_city="临汾",
        from_address="临汾建龙",
        to_city="郑州",
        to_address="郑州经开区",
        goods_name="钢卷",
        weight_ton=20,
        truck_type_required="高栏",
        truck_length_required="9.6米",
        load_time=runner.now + timedelta(days=1),
    )
    driver_customer = runner.customer("driver_new_driver", "司机-新车源", "13800000007")
    message = runner.ingest(driver_customer, messages[0], msg_key="driver_new_1")
    vehicles = runner.vehicles_for_customer(driver_customer)
    vehicle = vehicles[-1] if vehicles else None
    matches = runner.matches_for(cargo=cargo, vehicle=vehicle) if vehicle else []
    card = runner.message_card(message)
    result.add("消息解析为车源", message.classification == "driver", evidence=message.parsed_result)
    result.add("消息底部卡片绑定车源", has_message_card_entity(card, "driver", vehicle.id if vehicle else None), card=card)
    assert_field(result, "车辆当前位置", vehicle, "current_city", "临汾")
    assert_field(result, "车辆去向", vehicle, "target_city", "郑州")
    assert_field(result, "车辆车型", vehicle, "truck_type", "高栏")
    assert_field(result, "车辆车长", vehicle, "truck_length", "9.6米")
    result.add("车源找货源匹配成功", bool(active_matches(matches)), match_statuses=[match.status for match in matches])
    runner.add_common_snapshots(result, messages=[message], cargos=[cargo], vehicles=[vehicle] if vehicle else [], matches=matches)
    runner.finish(result)


def scenario_driver_update_destination_and_location(runner: AuditRunner) -> None:
    messages = [
        "车在郑州南三环，豫B22222，6米8高栏，拉15吨，想去合肥，今天下午可装。",
        "改跑周口，当前位置也换到开封服务区了。",
    ]
    result = runner.scenario("driver_update_destination_location", "车源", "修改目的地和当前位置", messages)
    driver_customer = runner.customer("driver_update_customer", "司机-改目的地", "13800000008")
    cargo_old_owner = runner.customer("driver_update_old_cargo", "货主-去合肥")
    cargo_new_owner = runner.customer("driver_update_new_cargo", "货主-去周口")
    old_cargo = runner.seed_cargo(
        cargo_old_owner,
        from_city="郑州",
        to_city="合肥",
        goods_name="普货",
        weight_ton=10,
        truck_type_required="高栏",
        truck_length_required="6.8米",
        load_time=runner.now + timedelta(hours=8),
    )
    new_cargo = runner.seed_cargo(
        cargo_new_owner,
        from_city="开封",
        to_city="周口",
        goods_name="建材",
        weight_ton=10,
        truck_type_required="高栏",
        truck_length_required="6.8米",
        load_time=runner.now + timedelta(hours=8),
    )
    first = runner.ingest(driver_customer, messages[0], msg_key="driver_update_1")
    vehicle = runner.vehicles_for_customer(driver_customer)[-1]
    before_matches = runner.matches_for(vehicle=vehicle)
    second = runner.ingest(driver_customer, messages[1], msg_key="driver_update_2")
    runner.db.expire_all()
    vehicle = runner.vehicles_for_customer(driver_customer)[-1]
    after_matches = runner.matches_for(vehicle=vehicle)
    active_cargo_ids = {match.cargo_id for match in active_matches(after_matches)}
    result.add("车源修改消息识别为更新", second.classification == "update", evidence=second.parsed_result)
    assert_field(result, "车辆去向已变更", vehicle, "target_city", "周口")
    result.add("车辆当前位置已变更到开封线索", "开封" in (vehicle.current_city or "") or "开封" in (vehicle.current_address or ""), vehicle=vehicle_snapshot(vehicle))
    result.add("修改后匹配周口货源", new_cargo.id in active_cargo_ids, active_cargo_ids=list(active_cargo_ids), new_cargo_id=new_cargo.id)
    result.add("修改后合肥货源不再活跃匹配", old_cargo.id not in active_cargo_ids, active_cargo_ids=list(active_cargo_ids), old_cargo_id=old_cargo.id)
    runner.add_common_snapshots(result, messages=[first, second], cargos=[old_cargo, new_cargo], vehicles=[vehicle], matches=[*before_matches, *after_matches])
    runner.finish(result)


def scenario_driver_update_specs(runner: AuditRunner) -> None:
    messages = [
        "人在临汾，晋E33333，4米2厢车，能拉8吨，去郑州，明早装。",
        "刚才那车不是4米2，是6米8高栏，载重改18吨。",
    ]
    result = runner.scenario("driver_update_specs", "车源", "修改车型/车长/载重", messages)
    driver_customer = runner.customer("driver_specs_customer", "司机-改车况", "13800000009")
    first = runner.ingest(driver_customer, messages[0], msg_key="driver_specs_1")
    second = runner.ingest(driver_customer, messages[1], msg_key="driver_specs_2")
    vehicle = runner.vehicles_for_customer(driver_customer)[-1]
    result.add("车况修改识别为更新", second.classification == "update", evidence=second.parsed_result)
    assert_field(result, "车长已更新", vehicle, "truck_length", "6.8米")
    assert_field(result, "车型已更新", vehicle, "truck_type", "高栏")
    assert_field(result, "载重已更新", vehicle, "capacity_ton", 18.0)
    runner.add_common_snapshots(result, messages=[first, second], vehicles=[vehicle])
    runner.finish(result)


def scenario_driver_cancel(runner: AuditRunner) -> None:
    messages = [
        "临汾有车，晋F44444，9米6高栏，装30吨，去郑州，今天能装。",
        "车坏了，这车不去了，先下线。",
    ]
    result = runner.scenario("driver_cancel", "车源", "取消车源", messages)
    cargo_owner = runner.customer("driver_cancel_cargo", "货主-车取消影响", "13800000010")
    cargo = runner.seed_cargo(
        cargo_owner,
        from_city="临汾",
        to_city="郑州",
        goods_name="钢材",
        weight_ton=20,
        truck_type_required="高栏",
        truck_length_required="9.6米",
        load_time=runner.now,
    )
    driver_customer = runner.customer("driver_cancel_customer", "司机-取消车", "13800000011")
    first = runner.ingest(driver_customer, messages[0], msg_key="driver_cancel_1")
    vehicle = runner.vehicles_for_customer(driver_customer)[-1]
    before_matches = runner.matches_for(cargo=cargo, vehicle=vehicle)
    second = runner.ingest(driver_customer, messages[1], msg_key="driver_cancel_2")
    runner.db.expire_all()
    vehicle = runner.db.get(Vehicle, vehicle.id)
    after_matches = runner.matches_for(cargo=cargo, vehicle=vehicle)
    result.add("车源取消消息识别为取消", second.classification == "cancel", evidence=second.parsed_result)
    assert_field(result, "车辆状态下线", vehicle, "status", "offline")
    result.add("取消后不再活跃匹配", not active_matches(after_matches), before=[m.status for m in before_matches], after=[m.status for m in after_matches])
    runner.add_common_snapshots(result, messages=[first, second], cargos=[cargo], vehicles=[vehicle], matches=[*before_matches, *after_matches])
    runner.finish(result)


def scenario_driver_multi_vehicle(runner: AuditRunner) -> None:
    messages = [
        "我这边两台车：一台晋G11111 9米6高栏在临汾去郑州明早，一台晋G22222 6米8厢车在侯马去西安后天，吨位都十来吨以上。"
    ]
    result = runner.scenario("driver_multi_vehicle", "车源", "一个司机多辆车", messages)
    customer = runner.customer("driver_multi_customer", "司机-多辆车", "13800000012")
    message = runner.ingest(customer, messages[0], msg_key="driver_multi_1")
    vehicles = runner.vehicles_for_customer(customer)
    card = runner.message_card(message)
    result.add("多车消息产生多条车源记录或多条卡片", len(vehicles) >= 2 or len(card.get("business_records") or []) >= 2, vehicles=[vehicle_snapshot(v) for v in vehicles], card=card)
    card_text = json.dumps(_compact(card), ensure_ascii=False, default=_json_default)
    result.add(
        "至少保留两个车牌线索",
        ("晋G11111" in card_text and "晋G22222" in card_text)
        or len({v.plate_number for v in vehicles if v.plate_number}) >= 2,
        vehicles=[v.plate_number for v in vehicles],
        card=card,
    )
    runner.add_common_snapshots(result, messages=[message], vehicles=vehicles)
    runner.finish(result)


def scenario_driver_context_phrases(runner: AuditRunner) -> None:
    messages = [
        "早上说的那车还在老地方，明天能装。",
        "刚才那车改跑周口。",
    ]
    result = runner.scenario("driver_context_phrases", "车源", "还在老地方/刚才那车/改跑周口", messages)
    customer = runner.customer("driver_context_customer", "司机-上下文短句", "13800000013")
    seeded = runner.seed_vehicle(
        customer,
        current_city="临汾",
        current_address="临汾建龙门口",
        target_city="郑州",
        truck_type="高栏",
        truck_length="9.6米",
        capacity_ton=30,
        plate_number="晋H55555",
        available_time=runner.now,
    )
    service = BusinessSessionService(runner.db)
    service.apply_classification(
        customer_id=customer.id,
        classification="driver",
        parsed_result={
            "from_city": "临汾",
            "from_address": "临汾建龙门口",
            "to_city": "郑州",
            "truck_type": "高栏",
            "truck_length": "9.6米",
            "capacity_ton": 30,
            "plate_number": "晋H55555",
            "date": runner.now.date().isoformat(),
            "_vehicle_id": seeded.id,
        },
        last_message_id=None,
    )
    first = runner.ingest(customer, messages[0], msg_key="driver_context_1")
    second = runner.ingest(customer, messages[1], msg_key="driver_context_2")
    runner.db.expire_all()
    vehicle = runner.db.get(Vehicle, seeded.id)
    first_card = runner.message_card(first)
    second_card = runner.message_card(second)
    result.add("老地方短句没有新建错误车源", len(runner.vehicles_for_customer(customer)) == 1, vehicles=[vehicle_snapshot(v) for v in runner.vehicles_for_customer(customer)])
    result.add("改跑周口识别为上下文更新", second.classification == "update", evidence=second.parsed_result, meta=second.parsing_meta)
    assert_field(result, "刚才那车目的地改为周口", vehicle, "target_city", "周口")
    result.add("上下文消息卡片绑定同一车源", has_message_card_entity(first_card, "driver", vehicle.id) and has_message_card_entity(second_card, "driver", vehicle.id), first_card=first_card, second_card=second_card)
    runner.add_common_snapshots(result, messages=[first, second], vehicles=[vehicle])
    runner.finish(result)


def scenario_matching_matrix(runner: AuditRunner) -> None:
    messages = [
        "矩阵覆盖：货源找车源、车源找货源、装货地/当前位置接近、卸货地/想去方向、车型、车长、载重、模糊地区、修改重匹配、取消不匹配。"
    ]
    result = runner.scenario("matching_matrix", "匹配", "匹配能力矩阵", messages)
    cargo_customer = runner.customer("matrix_cargo", "货主-矩阵")
    driver_customer = runner.customer("matrix_driver", "司机-矩阵", "13800000014")
    cargo = runner.seed_cargo(
        cargo_customer,
        from_city="郑州",
        from_address="郑州经开区",
        to_city="合肥",
        to_address="合肥肥东",
        goods_name="普货",
        weight_ton=12,
        truck_type_required="高栏",
        truck_length_required="6.8米",
        load_time=runner.now + timedelta(hours=6),
    )
    vehicle = runner.seed_vehicle(
        driver_customer,
        current_city="郑州",
        current_address=None,
        target_city="合肥",
        target_address="合肥肥东",
        truck_type="高栏",
        truck_length="6.8米",
        capacity_ton=18,
        plate_number="豫M12345",
        available_time=runner.now + timedelta(hours=5),
    )
    vehicle_run = MatchingService(runner.db).match_vehicle(vehicle.id)
    cargo_run = MatchingService(runner.db).match_cargo(cargo.id)
    matches = runner.matches_for(cargo=cargo, vehicle=vehicle)
    match = active_matches(matches)[-1] if active_matches(matches) else None
    details = match.details if match else {}
    result.add("货源找车源可生成/更新推荐", cargo_run["created"] + cargo_run["updated"] + len(active_matches(matches)) > 0, cargo_run=cargo_run)
    result.add("车源找货源可生成/更新推荐", vehicle_run["created"] + vehicle_run["updated"] + len(active_matches(matches)) > 0, vehicle_run=vehicle_run)
    result.add("装货地/当前位置接近纳入评分", (details.get("pickup") or {}).get("verdict") in {"near", "acceptable", "exact"}, pickup=details.get("pickup"))
    result.add("卸货地/想去方向匹配", (details.get("destination") or {}).get("verdict") in {"exact", "near", "route_near", "similar_direction"}, destination=details.get("destination"))
    result.add("车型匹配", (details.get("truck") or {}).get("type_match") is True, truck=details.get("truck"))
    result.add("车长匹配", (details.get("truck") or {}).get("length_match") is True, truck=details.get("truck"))
    result.add("载重匹配", (details.get("capacity") or {}).get("verdict") == "match", capacity=details.get("capacity"))
    runner.add_common_snapshots(result, cargos=[cargo], vehicles=[vehicle], matches=matches)
    runner.finish(result)


def scenario_conflict_ai_pending(runner: AuditRunner) -> None:
    messages = ["老地方那个货，发周口下面县里，4.2米要拉30吨，车型随便，今天能走就行。"]
    result = runner.scenario("conflict_ai_pending", "AI/Fallback", "模糊冲突触发 AI 失败 fallback 和 metadata", messages)
    customer = runner.customer("ai_pending_customer", "货主-AI待审")
    if runner.ai_failure:
        message = runner.ingest_with_ai_failure(customer, messages[0], msg_key="ai_pending_1")
    else:
        message = runner.ingest(customer, messages[0], msg_key="ai_pending_1")
    cargo = runner.cargo_for_customer(customer)
    meta = message.parsing_meta or {}
    result.add("AI 失败时保留 rule_ai_pending 或错误 metadata", meta.get("parse_source") in {"rule_ai_pending", "rule_context", "rule"} and (meta.get("ai_enrichment_needed") or meta.get("ai_enrichment_attempted") or "ai_error_code" in meta), meta=meta, parsed=message.parsed_result)
    result.add("冲突数据不生成强匹配", not active_matches(runner.matches_for(cargo=cargo)) if cargo else True, cargo=cargo_snapshot(cargo) if cargo else None, matches=[m.status for m in runner.matches_for(cargo=cargo)] if cargo else [])
    runner.add_common_snapshots(result, messages=[message], cargos=[cargo] if cargo else [], matches=runner.matches_for(cargo=cargo) if cargo else [])
    runner.finish(result)


SCENARIOS: list[Callable[[AuditRunner], None]] = [
    scenario_cargo_new_and_match,
    scenario_cargo_update_destination_context,
    scenario_cargo_update_weight_type_length,
    scenario_cargo_cancel,
    scenario_cargo_batch,
    scenario_cargo_incomplete,
    scenario_fuzzy_regions,
    scenario_abnormal_combinations,
    scenario_driver_new_and_match,
    scenario_driver_update_destination_and_location,
    scenario_driver_update_specs,
    scenario_driver_cancel,
    scenario_driver_multi_vehicle,
    scenario_driver_context_phrases,
    scenario_matching_matrix,
    scenario_conflict_ai_pending,
]


def summarize(results: list[ScenarioResult]) -> dict[str, Any]:
    by_category: dict[str, dict[str, int]] = {}
    for result in results:
        bucket = by_category.setdefault(result.category, {"passed": 0, "failed": 0, "checks_passed": 0, "checks_failed": 0})
        if result.passed:
            bucket["passed"] += 1
        else:
            bucket["failed"] += 1
        bucket["checks_passed"] += sum(1 for check in result.checks if check.passed)
        bucket["checks_failed"] += sum(1 for check in result.checks if not check.passed)
    return {
        "run_id": RUN_ID,
        "database_url": os.environ.get("DATABASE_URL"),
        "scenario_total": len(results),
        "scenario_passed": sum(1 for result in results if result.passed),
        "scenario_failed": sum(1 for result in results if not result.passed),
        "check_total": sum(len(result.checks) for result in results),
        "check_passed": sum(1 for result in results for check in result.checks if check.passed),
        "check_failed": sum(1 for result in results for check in result.checks if not check.passed),
        "by_category": by_category,
    }


def write_report(results: list[ScenarioResult], output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = summarize(results)
    report_path = output_dir / f"closed_loop_match_audit_{RUN_ID}.json"
    rows_path = output_dir / f"closed_loop_match_audit_rows_{RUN_ID}.jsonl"
    payload = {
        "summary": summary,
        "results": [
            {
                "scenario_id": result.scenario_id,
                "category": result.category,
                "title": result.title,
                "messages": result.messages,
                "passed": result.passed,
                "checks": [
                    {
                        "name": check.name,
                        "passed": check.passed,
                        "detail": check.detail,
                        "evidence": _compact(check.evidence),
                    }
                    for check in result.checks
                ],
                "snapshots": _compact(result.snapshots),
            }
            for result in results
        ],
    }
    report_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8")
    with rows_path.open("w", encoding="utf-8") as handle:
        for result in results:
            handle.write(
                json.dumps(
                    {
                        "scenario_id": result.scenario_id,
                        "category": result.category,
                        "title": result.title,
                        "passed": result.passed,
                        "messages": result.messages,
                        "checks": [
                            {
                                "name": check.name,
                                "passed": check.passed,
                                "detail": check.detail,
                                "evidence": _compact(check.evidence),
                            }
                            for check in result.checks
                        ],
                        "snapshots": _compact(result.snapshots),
                    },
                    ensure_ascii=False,
                    default=_json_default,
                )
                + "\n"
            )
    latest_path = output_dir / "closed_loop_match_audit_latest.json"
    latest_rows_path = output_dir / "closed_loop_match_audit_rows_latest.jsonl"
    latest_path.write_text(report_path.read_text(encoding="utf-8"), encoding="utf-8")
    latest_rows_path.write_text(rows_path.read_text(encoding="utf-8"), encoding="utf-8")
    return report_path, rows_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="data")
    parser.add_argument("--force-ai-failure", action="store_true")
    args = parser.parse_args()

    init_db()
    runner = AuditRunner(ai_failure=args.force_ai_failure)
    try:
        for scenario in SCENARIOS:
            scenario(runner)
    finally:
        results = list(runner.results)
        runner.close()
    report_path, rows_path = write_report(results, Path(args.output_dir))
    summary = summarize(results)
    print(json.dumps({"summary": summary, "report": str(report_path), "rows": str(rows_path)}, ensure_ascii=False, indent=2))
    return 0 if summary["scenario_failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
