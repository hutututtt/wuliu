from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from threading import Lock
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import func, or_, select
from sqlalchemy.exc import OperationalError

from app.api.routes.admin_readers import message_read as admin_message_read
from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.models import BusinessSession, Cargo, Customer, Driver, Message, Vehicle
from app.services.contextual_understanding import ContextualUnderstandingService
from app.services.matching_service import MatchingService
from app.services.message_classifier import MessageClassifier, load_city_words, load_site_words
from app.services.message_ingest import MessageIngestService
from app.services.reprocess_service import ReprocessService


RUN_ID = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
SIM_TAG = f"SIM_MSG_AUDIT_{RUN_ID}"
OPEN_KFID = f"wkf_msg_audit_{RUN_ID}"
REPORT_PATH = Path(f"data/message_management_nonstandard_audit_{RUN_ID}.json")
ROWS_PATH = Path(f"data/message_management_nonstandard_audit_rows_{RUN_ID}.jsonl")
LATEST_REPORT_PATH = Path("data/message_management_nonstandard_audit_latest.json")
LATEST_ROWS_PATH = Path("data/message_management_nonstandard_audit_rows_latest.jsonl")
AUDIT_CUSTOMER_ID_CACHE: set[int] = set()
AUDIT_CUSTOMER_ID_LOCK = Lock()


def configure_run_id(run_id: str) -> None:
    global RUN_ID, SIM_TAG, OPEN_KFID, REPORT_PATH, ROWS_PATH
    RUN_ID = run_id
    SIM_TAG = f"SIM_MSG_AUDIT_{RUN_ID}"
    OPEN_KFID = f"wkf_msg_audit_{RUN_ID}"
    REPORT_PATH = Path(f"data/message_management_nonstandard_audit_{RUN_ID}.json")
    ROWS_PATH = Path(f"data/message_management_nonstandard_audit_rows_{RUN_ID}.jsonl")

PLACEHOLDER_LOCATION_WORDS = {
    "老地方",
    "还是老地方",
    "不变",
    "原地方",
    "原装货地",
    "原地址",
    "郑州了",
}
DIRTY_ADDRESS_TOKENS = (
    "刚卸完在",
    "卸完在",
    "车在",
    "货在",
    "空着在",
    "现在在",
    "当前位置",
    "这边有车",
    "有车",
    "需要车",
    "想去",
    "能跑",
    "可跑",
    "找货",
)
DIRTY_CITY_TOKENS = (
    "那片",
    "下面县",
    "哪个园区",
    "附近园区",
    "周边",
    "附近",
    "周围",
    "都行",
    "都可以",
    "方向",
)
FUZZY_CITY_VALUES = {
    "沪苏杭",
    "江浙沪",
    "珠三角",
    "长三角",
    "周边",
    "附近",
    "老地方",
    "原地方",
    "不变",
}


OPENERS = [
    "哥",
    "老板",
    "姐",
    "师傅",
    "麻烦看下",
    "刚忙完才回",
    "别嫌我啰嗦哈",
    "我这边问好了",
    "先记一下",
    "这条别漏",
]
FILLERS = [
    "",
    "电话晚点补",
    "别催我我在厂里",
    "价别太猛",
    "能走就快点",
    "位置我等会发定位",
    "装卸都急",
    "你先帮我挂上",
    "别发群里太明显",
    "司机好说话最好",
]
PUNCT = ["，", " ", "、", "；", "\n", "。"]
GOODS = ["卷子", "钢卷", "冷货", "矿泉水", "破碎料", "设备", "日化", "木托盘", "钢板料", "水果"]
TRUCKS = ["高栏", "平板", "冷藏", "厢车", "箱货", "低板", "栏板"]
LENGTHS = ["13米", "13", "9.6米", "九六", "4.2", "17.5米", "6.8米"]
WEIGHTS = [8, 9, 10, 12, 13, 18, 20, 28, 30, 32, 35, 50, 55, 60]
TIME_WORDS = ["今天黑了前", "明早", "明儿一早", "后天上午", "今晚十一点后", "随时", "下午装", "等厂里放行"]
CITY_PAIRS = [
    ("建龙", "郑州", "周口"),
    ("高义", "西安", "咸阳"),
    ("临汾", "郑州", "洛阳"),
    ("侯马", "西安", "渭南"),
    ("太原", "上海", "苏州"),
    ("济南", "青岛", "潍坊"),
    ("南京", "合肥", "芜湖"),
    ("杭州", "宁波", "绍兴"),
    ("铜川", "运城", "临汾"),
    ("晋城", "郑州", "开封"),
    ("渭南", "西安", "宝鸡"),
    ("广州", "深圳", "东莞"),
]
KNOWN_TEST_CITIES = sorted(
    {city for pair in CITY_PAIRS for city in pair[1:]} | {pair[0] for pair in CITY_PAIRS},
    key=len,
    reverse=True,
)
AMBIGUOUS_FROM = [
    "建龙/高义那边",
    "建龙或高义厂门口",
    "铜川耀州那个场子",
    "侯马北边那个院",
    "太原南冷库",
    "临汾尧都西边",
    "晋钢附近",
    "龙钢门口",
]
KNOWN_SITE_ORIGINS = {
    "建龙",
    "高义",
    "晋钢",
    "龙钢",
}
AMBIGUOUS_TO = [
    "郑州周边",
    "沪苏杭都行",
    "西安附近园区",
    "周口下面县里",
    "合肥哪个园区都行",
    "青岛黄岛那片",
]
CHAT_NOISE = [
    "老板你先别催哈，我问问厂里，刚才那个安排有点玄乎，等我两分钟",
    "我在开车，等红灯了回你",
    "刚才发错人了，这句不用管",
    "你吃饭没，那个单子我还在问",
    "先别安排，我老板还没醒",
    "收到收到，我看看定位",
    "这个天气路上慢点吧",
]


class NoopRedis:
    def rpush(self, *_args: Any, **_kwargs: Any) -> None:
        return None

    def expire(self, *_args: Any, **_kwargs: Any) -> None:
        return None

    def setex(self, *_args: Any, **_kwargs: Any) -> None:
        return None


class NoopCelery:
    def send_task(self, *_args: Any, **_kwargs: Any) -> None:
        return None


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
    backup_path = db_path.with_name(f"{db_path.name}.backup_{RUN_ID}_before_msg_audit")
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
    }
    return {
        name: int(db.scalar(select(func.count()).select_from(model)) or 0)
        for name, model in models.items()
    }


def make_customer(db, external_userid: str, name: str, customer_type: str = "unknown") -> Customer:
    customer = db.scalar(
        select(Customer).where(Customer.wecom_external_userid == external_userid)
    )
    if customer:
        register_audit_customer(customer.id, customer.wecom_external_userid)
        return customer
    customer = Customer(
        customer_type=customer_type,
        name=name,
        phone=None,
        wecom_external_userid=external_userid,
        wecom_open_kfid=OPEN_KFID,
        source_channel="message_management_nonstandard_audit",
        tags=[SIM_TAG],
        common_routes=[],
        remark=f"{SIM_TAG} 5000 message-by-message audit",
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    register_audit_customer(customer.id, customer.wecom_external_userid)
    return customer


def register_audit_customer(customer_id: int | None, external_userid: str | None) -> None:
    if not customer_id or not str(external_userid or "").startswith(SIM_TAG):
        return
    with AUDIT_CUSTOMER_ID_LOCK:
        AUDIT_CUSTOMER_ID_CACHE.add(int(customer_id))


def normalize_number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def has_dirty_location(payload: dict[str, Any] | None) -> list[str]:
    dirty: list[str] = []
    for key in (
        "from_city",
        "to_city",
        "current_city",
        "target_city",
        "from_address",
        "to_address",
        "current_address",
        "target_address",
    ):
        value = str((payload or {}).get(key) or "").strip()
        if not value:
            continue
        if value in PLACEHOLDER_LOCATION_WORDS or any(word in value for word in PLACEHOLDER_LOCATION_WORDS):
            dirty.append(f"{key}={value}")
            continue
        if key.endswith("_city") or key in {"from_city", "to_city"}:
            if (
                value in FUZZY_CITY_VALUES
                or any(token in value for token in ("所在城市", "未知", "不确定", "无法确定"))
                or any(token in value for token in DIRTY_CITY_TOKENS)
            ):
                dirty.append(f"{key}={value}")
        elif any(token in value for token in DIRTY_ADDRESS_TOKENS):
            dirty.append(f"{key}={value}")
    return dirty


def stale_destination_addresses(
    parsed: dict[str, Any] | None,
    expected_to_city: str | None,
) -> list[str]:
    if not parsed or not expected_to_city:
        return []
    dirty: list[str] = []
    for key in ("to_address", "target_address"):
        value = parsed.get(key)
        if not isinstance(value, str) or not value.strip():
            continue
        if expected_to_city in value:
            continue
        if any(city in value for city in KNOWN_TEST_CITIES if city != expected_to_city):
            dirty.append(f"{key}={value}")
    return dirty


def origin_leaked_destination_addresses(parsed: dict[str, Any] | None) -> list[str]:
    if not parsed:
        return []
    leaks: list[str] = []
    to_city = MessageClassifier._clean_city(str(parsed.get("to_city") or ""))
    to_address = MessageClassifier._clean_address(str(parsed.get("to_address") or ""))
    if not to_city or not to_address or to_city in to_address:
        return leaks
    origin_values = [
        MessageClassifier._clean_address(str(parsed.get("from_address") or "")),
        MessageClassifier._clean_city(str(parsed.get("from_city") or "")),
    ]
    for origin in origin_values:
        if not origin or MessageClassifier._same_city(origin, to_city):
            continue
        if to_address == origin or to_address.startswith(origin) or origin.startswith(to_address):
            leaks.append(f"to_address={to_address}_origin={origin}")
            break
    return leaks


def parsed_value(record: dict[str, Any] | None, key: str) -> str:
    if not record:
        return ""
    value = record.get(key)
    if value in (None, "", 0):
        return ""
    return str(value)


def comparable_address_fragment(value: str | None) -> str:
    text = MessageClassifier._clean_address(str(value or ""))
    for suffix in ("那边", "这边", "附近", "周边"):
        if text.endswith(suffix):
            text = text[: -len(suffix)]
            break
    return MessageClassifier._clean_address(text)


def has_multi_candidate_marker(value: Any) -> bool:
    text = str(value or "")
    return any(token in text for token in ("或", "/", "、"))


def invented_ambiguous_origin_city(
    actual_city: str | None,
    expected_address_fragment: str | None,
    source_text: str,
) -> bool:
    if not actual_city or not has_multi_candidate_marker(expected_address_fragment):
        return False
    return actual_city not in source_text


def expected_truck_length(value: Any) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    if alias := MessageClassifier._normalize_compact_truck_length(text):
        return alias
    if text.endswith("米"):
        return text
    try:
        float(text)
    except ValueError:
        return text
    return f"{text}米"


def truck_length_value(value: Any) -> float | None:
    text = str(value or "").strip()
    if not text:
        return None
    chinese_decimal = re.search(r"(?P<major>\d{1,2})\s*米\s*(?P<minor>\d{1,2})(?!\d)", text)
    if chinese_decimal:
        return float(f"{chinese_decimal.group('major')}.{chinese_decimal.group('minor')}")
    if alias := MessageClassifier._normalize_compact_truck_length(text):
        text = alias
    match = re.search(r"\d+(?:\.\d+)?", text)
    return float(match.group()) if match else None


def positive_number(value: Any) -> float | None:
    if isinstance(value, bool) or value in (None, ""):
        return None
    if isinstance(value, int | float | Decimal):
        number = float(value)
    else:
        match = re.search(r"\d+(?:\.\d+)?", str(value))
        if not match:
            return None
        number = float(match.group())
    return number if number > 0 else None


def reasonable_weight_for_length(length: float) -> float | None:
    if length <= 4.3:
        return 8.0
    if length <= 6.9:
        return 15.0
    if length <= 9.7:
        return 25.0
    if length <= 13.8:
        return 38.0
    if length <= 17.6:
        return 60.0
    return None


def capacity_conflict_reason(record: dict[str, Any] | None) -> str | None:
    if not record:
        return None
    length = truck_length_value(record.get("truck_length") or record.get("truck_length_required"))
    weight = positive_number(
        record.get("weight_ton")
        or record.get("capacity_ton")
        or record.get("weight")
    )
    if length is None or weight is None:
        return None
    max_weight = reasonable_weight_for_length(length)
    if max_weight is not None and weight > max_weight:
        return f"length_{length:g}_weight_{weight:g}_max_{max_weight:g}"
    return None


def card_records_from_message(item: dict[str, Any]) -> list[dict[str, Any]]:
    api_records = item.get("business_records")
    if isinstance(api_records, list) and api_records:
        records = []
        for record in api_records:
            if not isinstance(record, dict):
                continue
            records.append(
                {
                    "type": record.get("type"),
                    "primary": record.get("primary"),
                    "details": record.get("details") or [],
                    "from": record.get("from"),
                    "to": record.get("to"),
                    "entity_type": record.get("entity_type"),
                    "entity_id": record.get("entity_id"),
                    "session_id": record.get("session_id"),
                }
            )
        if records:
            return records
    parsed = item.get("parsed_result") or {}
    batch_items = parsed.get("batch_items")
    if isinstance(batch_items, list):
        records = []
        for batch_item in batch_items:
            if not isinstance(batch_item, dict):
                continue
            classification = str(batch_item.get("classification") or item.get("classification") or "")
            record = batch_item.get("parsed_result") if isinstance(batch_item.get("parsed_result"), dict) else batch_item
            built = build_card_record(classification, record)
            if built:
                records.append(built)
        return records
    built = build_card_record(str(item.get("classification") or ""), parsed)
    return [built] if built else []


def build_card_record(classification: str, record: dict[str, Any] | None) -> dict[str, Any] | None:
    route_from = (
        parsed_value(record, "from_city")
        or parsed_value(record, "current_city")
        or parsed_value(record, "from_address")
    )
    route_to = (
        parsed_value(record, "to_city")
        or parsed_value(record, "target_city")
        or parsed_value(record, "to_address")
    )
    route = f"{route_from} -> {route_to}" if route_from and route_to else route_from or route_to
    plate = parsed_value(record, "plate_number")
    goods = parsed_value(record, "goods_name")
    reason = parsed_value(record, "reason")
    truck_type = parsed_value(record, "truck_type") or parsed_value(record, "truck_type_required")
    truck_length = parsed_value(record, "truck_length") or parsed_value(record, "truck_length_required")
    weight = parsed_value(record, "weight_ton") or parsed_value(record, "capacity_ton")
    primary = route or plate or goods or reason
    details = [
        item
        for item in [
            plate if plate and route else "",
            goods,
            truck_type,
            truck_length,
            f"{weight}吨" if weight else "",
            parsed_value(record, "date") or parsed_value(record, "load_time") or parsed_value(record, "available_time"),
        ]
        if item
    ]
    if classification in {"cargo", "driver"}:
        if not primary and not details:
            return None
        return {"type": classification, "primary": primary, "details": details}
    if classification in {"update", "confirm", "reject", "cancel", "complete"}:
        if not primary and not details:
            return None
        return {"type": classification, "primary": primary, "details": details or [classification]}
    return None


def random_phone(rng: random.Random, index: int) -> str:
    return f"139{index % 100000000:08d}"


def random_plate(rng: random.Random, index: int) -> str:
    province = rng.choice(["晋", "豫", "鲁", "陕", "冀", "皖", "苏", "浙"])
    letter = rng.choice("ABCDEFGHJKLMNPQRSTUVWXYZ")
    return f"{province}{letter}{index % 100000:05d}"


def join_parts(rng: random.Random, parts: list[str]) -> str:
    return "".join(part + (rng.choice(PUNCT) if idx < len(parts) - 1 else "") for idx, part in enumerate(parts) if part)


def cargo_create_text(
    rng: random.Random,
    *,
    from_city: str,
    to_city: str,
    goods: str,
    weight: int,
    truck: str,
    length: str,
    ambiguous: bool,
) -> tuple[str, str | None, str | None]:
    origin = rng.choice(AMBIGUOUS_FROM) if ambiguous else from_city
    site_only_words = (set(load_site_words()) - set(load_city_words())) | KNOWN_SITE_ORIGINS
    origin_is_site = any(site and site in origin for site in site_only_words)
    expected_from_address_contains = (
        origin if origin_is_site or any(token in origin for token in ("或", "/", "、")) else None
    )
    expected_from_city = None if expected_from_address_contains else (
        MessageClassifier._city_from_address(origin) or origin
    )
    templates = [
        [rng.choice(OPENERS), f"{rng.choice(TIME_WORDS)}厂里催", f"货在{origin}", f"{weight}来吨{goods}", f"先奔{to_city}", f"{length}{truck}能装就行", rng.choice(FILLERS)],
        [rng.choice(OPENERS), f"{origin}有{weight}吨{goods}需要车", f"去{to_city}", f"{length}{truck}", rng.choice(TIME_WORDS), rng.choice(FILLERS)],
        [f"不是广告哈", f"{origin}那个场子{weight}吨{goods}", f"到{to_city}", f"{truck}{length}", rng.choice(FILLERS)],
        [f"{from_city}到{to_city}", f"{goods}{weight}吨", f"{length}{truck}", rng.choice(TIME_WORDS), rng.choice(FILLERS)],
    ]
    template = rng.choice(templates)
    if template[0] == f"{from_city}到{to_city}":
        if any(site and site in from_city for site in site_only_words):
            expected_from_city = None
            expected_from_address_contains = from_city
        else:
            expected_from_city = from_city
            expected_from_address_contains = None
    return join_parts(rng, template).strip(), expected_from_city, expected_from_address_contains


def cargo_update_text(
    rng: random.Random,
    *,
    old_to: str,
    new_to: str,
    goods: str,
    weight: int,
) -> str:
    templates = [
        [f"刚那个别去{old_to}了", f"改{new_to}", "装货还是老地方", "吨位不变", rng.choice(FILLERS)],
        [f"前面那票{goods}目的地换成{new_to}", f"{old_to}不要去了", "货还是原地方", rng.choice(TIME_WORDS)],
        [f"别发往{old_to}", f"卸货地改到{new_to}", f"{weight}吨不动", "车到了先联系我"],
        [f"刚才说错了", f"还是到{new_to}", "其他都不变", rng.choice(FILLERS)],
    ]
    return join_parts(rng, rng.choice(templates)).strip()


def cargo_cancel_text(rng: random.Random) -> str:
    return rng.choice(
        [
            "这票先黄了，厂里不发了，前面那个匹配先别通知",
            "先不走了，货主那边卡住了",
            "货取消，别给司机说了我怕麻烦",
            "今天这票不发了，后面有了再说",
        ]
    )


def cargo_supplement_text(rng: random.Random, *, to_city: str) -> str:
    return rng.choice(
        [
            f"补一下，卸货到{to_city}，明早八点以后都行",
            f"电话就是这个号，装货还是原地址，送到{to_city}",
            f"补充一下车型要求，目的地{to_city}别写错",
        ]
    )


def driver_create_text(
    rng: random.Random,
    *,
    from_city: str,
    to_city: str,
    truck: str,
    length: str,
    weight: int,
    plate: str,
    ambiguous: bool,
) -> tuple[str, str]:
    origin = rng.choice([from_city, f"{from_city}南", f"{from_city}高速口", "刚卸完在" + from_city])
    expected_from_city = MessageClassifier._city_from_address(origin) or from_city
    if origin.startswith(from_city):
        expected_from_city = from_city
    destination = rng.choice(AMBIGUOUS_TO) if ambiguous else to_city
    templates = [
        [plate, f"空着在{origin}", f"{length}{truck}", f"{weight}吨以内", f"去{destination}方向都中", rng.choice(TIME_WORDS)],
        [plate, f"{origin}这边有车", f"{length}{truck}", f"想去{destination}", f"师傅说{weight}吨小意思", rng.choice(FILLERS)],
        [f"刚卸完在{from_city}", f"{plate}", f"{truck}{length}", f"{destination}能跑", f"{rng.choice(TIME_WORDS)}以后"],
        [f"车在{origin}", plate, f"{length}米{truck}", f"找{destination}货", f"载重{weight}左右", rng.choice(FILLERS)],
        [f"{origin}这边有车", f"{length}{truck}", f"想去{destination}", f"师傅说{weight}吨小意思", rng.choice(FILLERS)],
        [f"刚卸完在{from_city}", f"{plate}", f"{truck}{length}", f"{destination}能跑", f"{rng.choice(TIME_WORDS)}以后"],
        [f"车在{origin}", f"{length}米{truck}", f"找{destination}货", f"载重{weight}左右", rng.choice(FILLERS)],
    ]
    return join_parts(rng, rng.choice(templates)).strip(), expected_from_city


def driver_update_text(rng: random.Random, *, old_to: str, new_to: str) -> str:
    return rng.choice(
        [
            f"刚那车不去{old_to}了，改跑{new_to}，车还在老地方",
            f"司机说{old_to}方向不顺了，换{new_to}吧",
            f"目的地改{new_to}，车长车型不变，还是原司机",
            f"还是去{new_to}，刚才{old_to}是我听岔了",
        ]
    )


def standalone_ambiguous_text(rng: random.Random, index: int) -> tuple[str, dict[str, Any]]:
    goods = rng.choice(GOODS)
    weight = rng.choice(WEIGHTS)
    truck = rng.choice(TRUCKS)
    length = rng.choice(LENGTHS)
    from_text = rng.choice(AMBIGUOUS_FROM)
    to_text = rng.choice(AMBIGUOUS_TO)
    text = join_parts(
        rng,
        [
            rng.choice(OPENERS),
            f"{from_text}有一票{goods}",
            f"{weight}吨上下",
            f"去{to_text}",
            f"{length}{truck}",
            rng.choice(FILLERS),
            random_phone(rng, index) if rng.random() < 0.25 else "",
        ],
    ).strip()
    return text, {"classification": "cargo", "entity": "cargo", "expect_ai": True, "card": True}


def batch_text(rng: random.Random) -> tuple[str, dict[str, Any]]:
    first = rng.choice(CITY_PAIRS)
    second = rng.choice(CITY_PAIRS)
    third = rng.choice(CITY_PAIRS)
    first_goods = rng.choice(GOODS)
    first_weight = rng.choice(WEIGHTS)
    first_truck = rng.choice(TRUCKS)
    second_goods = rng.choice(GOODS)
    second_weight = rng.choice(WEIGHTS)
    second_length = rng.choice(LENGTHS)
    third_goods = rng.choice(GOODS)
    third_weight = rng.choice(WEIGHTS)
    text = "\n".join(
        [
            "@所有人 别刷屏哈",
            f"{first[0]}到{first[1]} {first_goods} {first_weight}吨 {first_truck}",
            f"{second[0]}至{second[1]} {second_goods} {second_weight} {second_length}",
            f"{third[0]}->{third[1]} {third_goods} {third_weight}吨",
            "电话同微信，别半夜打",
        ]
    )
    return text, {
        "classification": "cargo",
        "entity": "cargo",
        "card": True,
        "batch": True,
        "batch_min_count": 3,
        "batch_items": [
            {
                "classification": "cargo",
                "from_city": first[0],
                "to_city": first[1],
                "goods": first_goods,
                "weight_ton": float(first_weight),
                "truck_type": first_truck,
            },
            {
                "classification": "cargo",
                "from_city": second[0],
                "to_city": second[1],
                "goods": second_goods,
                "weight_ton": float(second_weight),
                "truck_length": expected_truck_length(second_length),
            },
            {
                "classification": "cargo",
                "from_city": third[0],
                "to_city": third[1],
                "goods": third_goods,
                "weight_ton": float(third_weight),
            },
        ],
    }


def generate_cases(count: int, seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    cases: list[dict[str, Any]] = []
    thread = 0

    def add(case: dict[str, Any]) -> None:
        if len(cases) >= count:
            return
        case["index"] = len(cases) + 1
        cases.append(case)

    while len(cases) < count:
        thread += 1
        scenario = rng.choices(
            [
                "cargo_update_chain",
                "driver_update_chain",
                "standalone_cargo",
                "standalone_driver",
                "chat_noise",
                "batch",
                "cancel_chain",
            ],
            weights=[30, 18, 20, 14, 8, 4, 6],
            k=1,
        )[0]
        pair = rng.choice(CITY_PAIRS)
        from_city, old_to, new_to = pair
        goods = rng.choice(GOODS)
        weight = rng.choice(WEIGHTS)
        truck = rng.choice(TRUCKS)
        length = rng.choice(LENGTHS)
        key = f"thread_{thread:05d}"
        external_userid = f"{SIM_TAG}_{key}"

        if scenario == "cargo_update_chain":
            cargo_text, expected_from_city, expected_from_address_contains = cargo_create_text(
                rng,
                from_city=from_city,
                to_city=old_to,
                goods=goods,
                weight=weight,
                truck=truck,
                length=length,
                ambiguous=True,
            )
            expect = {
                "classification": "cargo",
                "entity": "cargo",
                "to_city": old_to,
                "goods": goods,
                "weight_ton": float(weight),
                "truck_type": truck,
                "truck_length": expected_truck_length(length),
                "card": True,
                "expect_ai": True,
            }
            if expected_from_city:
                expect["from_city"] = expected_from_city
            if expected_from_address_contains:
                expect["from_address_contains"] = expected_from_address_contains
            add(
                {
                    "code": "cargo_create_messy",
                    "reference_key": key,
                    "external_userid": external_userid,
                    "customer_name": f"逐条审计货主-{thread:05d}",
                    "text": cargo_text,
                    "expect": expect,
                }
            )
            add(
                {
                    "code": "cargo_update_reference",
                    "reference_key": key,
                    "external_userid": external_userid,
                    "customer_name": f"逐条审计货主-{thread:05d}",
                    "text": cargo_update_text(
                        rng,
                        old_to=old_to,
                        new_to=new_to,
                        goods=goods,
                        weight=weight,
                    ),
                    "expect": {
                        "classification": "update",
                        "entity": "cargo",
                        "same_entity": True,
                        "to_city": new_to,
                        "card": True,
                    },
                }
            )
            if rng.random() < 0.35:
                add(
                    {
                        "code": "cargo_update_supplement",
                        "reference_key": key,
                        "external_userid": external_userid,
                        "customer_name": f"逐条审计货主-{thread:05d}",
                        "text": cargo_supplement_text(rng, to_city=new_to),
                        "expect": {
                            "classification": "update",
                            "entity": "cargo",
                            "same_entity": True,
                            "to_city": new_to,
                            "card": True,
                        },
                    }
                )
            continue

        if scenario == "cancel_chain":
            cargo_text, expected_from_city, expected_from_address_contains = cargo_create_text(
                rng,
                from_city=from_city,
                to_city=old_to,
                goods=goods,
                weight=weight,
                truck=truck,
                length=length,
                ambiguous=False,
            )
            expect = {
                "classification": "cargo",
                "entity": "cargo",
                "to_city": old_to,
                "goods": goods,
                "weight_ton": float(weight),
                "truck_type": truck,
                "truck_length": expected_truck_length(length),
                "card": True,
            }
            if expected_from_city:
                expect["from_city"] = expected_from_city
            if expected_from_address_contains:
                expect["from_address_contains"] = expected_from_address_contains
            add(
                {
                    "code": "cargo_create_before_cancel",
                    "reference_key": key,
                    "external_userid": external_userid,
                    "customer_name": f"逐条审计取消货主-{thread:05d}",
                    "text": cargo_text,
                    "expect": expect,
                }
            )
            add(
                {
                    "code": "cargo_cancel_reference",
                    "reference_key": key,
                    "external_userid": external_userid,
                    "customer_name": f"逐条审计取消货主-{thread:05d}",
                    "text": cargo_cancel_text(rng),
                    "expect": {
                        "classification": "cancel",
                        "entity": "cargo",
                        "same_entity": True,
                        "status": "cancelled",
                        "card": True,
                    },
                }
            )
            continue

        if scenario == "driver_update_chain":
            plate = random_plate(rng, thread)
            driver_text, expected_from_city = driver_create_text(
                rng,
                from_city=from_city,
                to_city=old_to,
                truck=truck,
                length=length,
                weight=weight,
                plate=plate,
                ambiguous=True,
            )
            driver_expect = {
                "classification": "driver",
                "entity": "driver",
                "from_city": expected_from_city,
                "truck_type": truck,
                "truck_length": expected_truck_length(length),
                "card": True,
                "expect_ai": True,
            }
            if plate in driver_text:
                driver_expect["plate_number"] = plate
            add(
                {
                    "code": "driver_create_messy",
                    "reference_key": key,
                    "external_userid": external_userid,
                    "customer_name": f"逐条审计司机-{thread:05d}",
                    "text": driver_text,
                    "expect": driver_expect,
                }
            )
            add(
                {
                    "code": "driver_update_reference",
                    "reference_key": key,
                    "external_userid": external_userid,
                    "customer_name": f"逐条审计司机-{thread:05d}",
                    "text": driver_update_text(rng, old_to=old_to, new_to=new_to),
                    "expect": {
                        "classification": "update",
                        "entity": "driver",
                        "same_entity": True,
                        "from_city": expected_from_city,
                        "to_city": new_to,
                        "card": True,
                    },
                }
            )
            continue

        if scenario == "standalone_cargo":
            text, expect = standalone_ambiguous_text(rng, thread)
            add(
                {
                    "code": "standalone_ambiguous_cargo",
                    "reference_key": key,
                    "external_userid": external_userid,
                    "customer_name": f"逐条审计散货-{thread:05d}",
                    "text": text,
                    "expect": expect,
                }
            )
            continue

        if scenario == "standalone_driver":
            plate = random_plate(rng, thread)
            driver_text, expected_from_city = driver_create_text(
                rng,
                from_city=from_city,
                to_city=old_to,
                truck=truck,
                length=length,
                weight=weight,
                plate=plate,
                ambiguous=True,
            )
            driver_expect = {
                "classification": "driver",
                "entity": "driver",
                "from_city": expected_from_city,
                "truck_type": truck,
                "truck_length": expected_truck_length(length),
                "card": True,
                "expect_ai": True,
            }
            if plate in driver_text:
                driver_expect["plate_number"] = plate
            add(
                {
                    "code": "standalone_messy_driver",
                    "reference_key": key,
                    "external_userid": external_userid,
                    "customer_name": f"逐条审计散车-{thread:05d}",
                    "text": driver_text,
                    "expect": driver_expect,
                }
            )
            continue

        if scenario == "batch":
            text, expect = batch_text(rng)
            add(
                {
                    "code": "batch_mixed_business",
                    "reference_key": key,
                    "external_userid": external_userid,
                    "customer_name": f"逐条审计批量-{thread:05d}",
                    "text": text,
                    "expect": expect,
                }
            )
            continue

        add(
            {
                "code": "chat_noise",
                "reference_key": key,
                "external_userid": external_userid,
                "customer_name": f"逐条审计闲聊-{thread:05d}",
                "text": rng.choice(CHAT_NOISE),
                "expect": {
                    "classification": "chat",
                    "entity": "none",
                    "card": False,
                },
            }
        )

    return cases[:count]


def customer_entity_ids(db, customer_id: int) -> dict[str, set[int]]:
    cargo_ids = set(
        db.scalars(select(Cargo.id).where(Cargo.customer_id == customer_id)).all()
    )
    driver_ids = set(
        db.scalars(select(Driver.id).where(Driver.customer_id == customer_id)).all()
    )
    vehicle_ids: set[int] = set()
    if driver_ids:
        vehicle_ids = set(
            db.scalars(select(Vehicle.id).where(Vehicle.driver_id.in_(driver_ids))).all()
        )
    return {"cargo": cargo_ids, "driver": driver_ids, "vehicle": vehicle_ids}


def latest_session(db, customer_id: int) -> BusinessSession | None:
    return db.scalar(
        select(BusinessSession)
        .where(BusinessSession.customer_id == customer_id)
        .order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
        .limit(1)
    )


def message_sessions(db, customer_id: int, message_id: int | None) -> list[BusinessSession]:
    if not message_id:
        return []
    return list(
        db.scalars(
            select(BusinessSession)
            .where(
                BusinessSession.customer_id == customer_id,
                BusinessSession.last_message_id == message_id,
            )
            .order_by(BusinessSession.id.asc())
        ).all()
    )


def related_message_sessions(
    db,
    customer_id: int,
    message: Message | None,
) -> list[BusinessSession]:
    if not message or not customer_id:
        return []
    sessions = list(
        db.scalars(
            select(BusinessSession)
            .where(
                BusinessSession.customer_id == customer_id,
                or_(
                    BusinessSession.last_message_id == message.id,
                    func.json_extract(
                        BusinessSession.state,
                        "$._generated_by_message_id",
                    )
                    == message.id,
                ),
            )
            .order_by(BusinessSession.id.asc())
        ).all()
    )
    sessions_by_id = {session.id: session for session in sessions}
    if message.classification == "update":
        candidates = db.scalars(
            select(BusinessSession)
            .where(BusinessSession.customer_id == customer_id)
            .order_by(BusinessSession.updated_at.desc(), BusinessSession.id.desc())
            .limit(20)
        ).all()
        for session in candidates:
            if session.id in sessions_by_id:
                continue
            if session_references_message(session, message.id) or session_matches_update_message(
                session,
                message,
            ):
                sessions_by_id[session.id] = session
    return sorted(sessions_by_id.values(), key=lambda session: session.id)


def session_references_message(session: BusinessSession, message_id: int) -> bool:
    state = session.state or {}
    raw_ids = state.get("_updated_by_message_ids")
    if isinstance(raw_ids, list):
        return str(message_id) in {str(raw_id) for raw_id in raw_ids}
    return False


def session_matches_update_message(session: BusinessSession, message: Message) -> bool:
    parsed = message.parsed_result or {}
    if not isinstance(parsed, dict) or not parsed:
        return False
    state = session.state or {}
    if not state:
        return False
    score = 0
    strong_score = 0
    for parsed_key, state_keys, strong in (
        ("from_city", ("from_city", "current_city"), False),
        ("from_address", ("from_address", "current_address"), False),
        ("to_city", ("to_city", "target_city"), True),
        ("to_address", ("to_address", "target_address"), False),
        ("goods_name", ("goods_name",), True),
        ("plate_number", ("plate_number",), True),
        ("truck_type", ("truck_type",), False),
        ("truck_length", ("truck_length",), False),
    ):
        if parsed_matches_state(parsed.get(parsed_key), state, state_keys):
            score += 1
            if strong:
                strong_score += 1
    for parsed_key, state_keys, strong in (
        ("weight_ton", ("weight_ton",), False),
        ("capacity_ton", ("capacity_ton", "weight_ton"), False),
        ("volume_cbm", ("volume_cbm",), False),
    ):
        if number_matches_state(parsed.get(parsed_key), state, state_keys):
            score += 1
            if strong:
                strong_score += 1
    return score >= 3 or (score >= 2 and strong_score >= 1)


def parsed_matches_state(
    parsed_value: Any,
    state: dict[str, Any],
    state_keys: tuple[str, ...],
) -> bool:
    parsed_text = normalize_match_text(parsed_value)
    if not parsed_text:
        return False
    for key in state_keys:
        state_text = normalize_match_text(state.get(key))
        if state_text and (
            parsed_text == state_text
            or parsed_text in state_text
            or state_text in parsed_text
        ):
            return True
    return False


def number_matches_state(
    parsed_value: Any,
    state: dict[str, Any],
    state_keys: tuple[str, ...],
) -> bool:
    parsed_number = as_float(parsed_value)
    if parsed_number is None:
        return False
    for key in state_keys:
        state_number = as_float(state.get(key))
        if state_number is not None and abs(parsed_number - state_number) < 0.01:
            return True
    return False


def normalize_match_text(value: Any) -> str:
    if value in (None, "", 0):
        return ""
    return str(value).strip().lower().replace(" ", "")


def as_float(value: Any) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def latest_cargo(db, customer_id: int) -> Cargo | None:
    return db.scalar(
        select(Cargo)
        .where(Cargo.customer_id == customer_id)
        .order_by(Cargo.updated_at.desc(), Cargo.id.desc())
        .limit(1)
    )


def cargos_by_ids(db, cargo_ids: set[int]) -> dict[int, Cargo]:
    if not cargo_ids:
        return {}
    return {
        cargo.id: cargo
        for cargo in db.scalars(select(Cargo).where(Cargo.id.in_(cargo_ids))).all()
    }


def batch_expected_count(
    expect: dict[str, Any],
    message: Message,
    cards: list[dict[str, Any]],
) -> int:
    parsed = message.parsed_result or {}
    candidates = [
        int(expect.get("batch_min_count") or 0),
        len(expect.get("batch_items") or []),
        len(cards),
    ]
    batch_count = parsed.get("batch_count")
    if isinstance(batch_count, int | float):
        candidates.append(int(batch_count))
    batch_items = parsed.get("batch_items")
    if isinstance(batch_items, list):
        candidates.append(len(batch_items))
    return max(candidates or [1], default=1)


def latest_vehicle(db, customer_id: int) -> Vehicle | None:
    driver_ids = db.scalars(select(Driver.id).where(Driver.customer_id == customer_id)).all()
    if not driver_ids:
        return None
    return db.scalar(
        select(Vehicle)
        .where(Vehicle.driver_id.in_(driver_ids))
        .order_by(Vehicle.updated_at.desc(), Vehicle.id.desc())
        .limit(1)
    )


def _same_number(left: Any, right: Any) -> bool:
    left_number = normalize_number(left)
    right_number = normalize_number(right)
    if left_number is None or right_number is None:
        return left in (None, "") and right in (None, "")
    return round(left_number, 2) == round(right_number, 2)


def _same_value(left: Any, right: Any) -> bool:
    if isinstance(left, int | float) or isinstance(right, int | float):
        return _same_number(left, right)
    return str(left or "").strip() == str(right or "").strip()


def _assert_cargo_fields(
    cargo: Cargo,
    expect: dict[str, Any],
    issues: list[str],
    *,
    prefix: str = "cargo",
) -> None:
    checks = [
        ("from_city", cargo.from_city),
        ("to_city", cargo.to_city),
        ("goods", cargo.goods_name),
        ("weight_ton", cargo.weight_ton),
        ("truck_type", cargo.truck_type_required),
        ("truck_length", cargo.truck_length_required),
    ]
    for key, actual in checks:
        expected = expect.get(key)
        if expected in (None, ""):
            continue
        if not _same_value(actual, expected):
            issues.append(f"{prefix}_{key}_expected_{expected}_got_{actual}")


def _assert_vehicle_fields(
    vehicle: Vehicle,
    expect: dict[str, Any],
    issues: list[str],
    *,
    prefix: str = "vehicle",
) -> None:
    checks = [
        ("plate_number", vehicle.plate_number),
        ("from_city", vehicle.current_city),
        ("to_city", vehicle.target_city),
        ("truck_type", vehicle.truck_type),
        ("truck_length", vehicle.truck_length),
        ("capacity_ton", vehicle.capacity_ton),
    ]
    for key, actual in checks:
        expected = expect.get(key)
        if expected in (None, ""):
            continue
        if key == "plate_number" and str(expected) not in str(expect.get("_text", expected)):
            continue
        if not _same_value(actual, expected):
            issues.append(f"{prefix}_{key}_expected_{expected}_got_{actual}")


def message_management_item(db, external_msg_id: str) -> dict[str, Any] | None:
    message = db.scalar(
        select(Message).where(Message.external_msg_id == external_msg_id).limit(1)
    )
    if not message:
        return None
    return admin_message_read(db, message).model_dump()


def validate_case(
    db,
    *,
    case: dict[str, Any],
    customer: Customer,
    message: Message,
    before_ids: dict[str, set[int]],
    runtime_context: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    expect = case["expect"]
    external_msg_id = message.external_msg_id or ""
    item = message_management_item(db, external_msg_id)
    cards = card_records_from_message(item or {})
    after_ids = customer_entity_ids(db, customer.id)
    session = latest_session(db, customer.id)
    sessions_for_message = related_message_sessions(db, customer.id, message)
    cargo = latest_cargo(db, customer.id)
    vehicle = latest_vehicle(db, customer.id)
    issues: list[str] = []
    warnings: list[str] = []

    if item is None:
        issues.append("message_management_missing")
    if expect.get("classification") and message.classification != expect["classification"]:
        if not (expect.get("batch") and message.classification in {"cargo", "mixed"}):
            issues.append(f"classification_expected_{expect['classification']}_got_{message.classification}")

    if expect.get("card") and not cards:
        issues.append("business_card_missing")
    if expect.get("card") is False and cards:
        issues.append("unexpected_business_card")
    if expect.get("batch"):
        expected_card_count = batch_expected_count(expect, message, cards)
        if len(cards) < expected_card_count:
            issues.append(f"business_card_count_expected_at_least_{expected_card_count}_got_{len(cards)}")
        card_entity_ids = {
            int(card["entity_id"])
            for card in cards
            if str(card.get("entity_id") or "").isdigit()
        }
        if card_entity_ids and len(card_entity_ids) < expected_card_count:
            issues.append(
                f"business_card_entity_ids_expected_at_least_{expected_card_count}_got_{len(card_entity_ids)}"
            )
    elif expect.get("batch_min_count") and len(cards) < int(expect["batch_min_count"]):
        issues.append(f"business_card_count_expected_at_least_{expect['batch_min_count']}_got_{len(cards)}")

    parse_source = str((message.parsing_meta or {}).get("parse_source") or "")
    dirty = has_dirty_location(message.parsed_result or {})
    ai_not_required_when_clean = (
        parse_source == "rule"
        and not dirty
        and message.classification == expect.get("classification")
        and bool(cards) == bool(expect.get("card"))
    )
    ai_disabled = str(os.getenv("AI_PROVIDER") or "").lower() in {"", "none", "off", "false"}
    if (
        expect.get("expect_ai")
        and not ai_disabled
        and not parse_source.startswith("deepseek")
        and not ai_not_required_when_clean
    ):
        issues.append(f"deepseek_not_triggered_parse_source_{parse_source or 'missing'}")

    if dirty:
        issues.append(f"dirty_location_in_message:{'|'.join(dirty)}")
    if expected_to_city := expect.get("to_city"):
        if stale_addresses := stale_destination_addresses(message.parsed_result or {}, expected_to_city):
            issues.append(f"stale_destination_address_in_message:{'|'.join(stale_addresses)}")
    if origin_leaks := origin_leaked_destination_addresses(message.parsed_result or {}):
        issues.append(f"origin_leaked_destination_address_in_message:{'|'.join(origin_leaks)}")
    capacity_reason = capacity_conflict_reason(message.parsed_result or {})
    ai_reasons = [
        str(reason)
        for reason in ((message.parsing_meta or {}).get("ai_enrichment_reasons") or [])
    ]
    if capacity_reason and not any(reason.startswith("capacity_conflict:") for reason in ai_reasons):
        warnings.append(f"capacity_conflict_not_flagged:{capacity_reason}")
    if session and (session_dirty := has_dirty_location(session.state or {})):
        issues.append(f"dirty_location_in_session:{'|'.join(session_dirty)}")
    for bound_session in sessions_for_message:
        if bound_session is session:
            continue
        if session_dirty := has_dirty_location(bound_session.state or {}):
            issues.append(f"dirty_location_in_session_{bound_session.id}:{'|'.join(session_dirty)}")
    if session and (expected_to_city := expect.get("to_city")):
        if stale_addresses := stale_destination_addresses(session.state or {}, expected_to_city):
            issues.append(f"stale_destination_address_in_session:{'|'.join(stale_addresses)}")
    if session and (origin_leaks := origin_leaked_destination_addresses(session.state or {})):
        issues.append(f"origin_leaked_destination_address_in_session:{'|'.join(origin_leaks)}")

    entity = expect.get("entity")
    if entity == "none":
        if after_ids["cargo"] - before_ids["cargo"]:
            issues.append("chat_created_cargo")
        if after_ids["vehicle"] - before_ids["vehicle"]:
            issues.append("chat_created_vehicle")

    if entity == "cargo":
        if expect.get("batch"):
            new_cargo_ids = after_ids["cargo"] - before_ids["cargo"]
            expected_count = batch_expected_count(expect, message, cards)
            if len(new_cargo_ids) < expected_count:
                issues.append(f"cargo_count_expected_at_least_{expected_count}_got_{len(new_cargo_ids)}")
            if not new_cargo_ids:
                issues.append("cargo_missing")
            states = [bound_session.state or {} for bound_session in sessions_for_message]
            if not states and session:
                states = [session.state or {}]
            cargo_ids: set[int] = set()
            batch_map: dict[str, int] = {}
            for state in states:
                for cargo_id in state.get("_cargo_ids") or []:
                    if str(cargo_id).isdigit():
                        cargo_ids.add(int(cargo_id))
                if str(state.get("_cargo_id") or "").isdigit():
                    cargo_ids.add(int(state["_cargo_id"]))
                raw_batch_map = state.get("_cargo_id_by_batch_item") or {}
                if isinstance(raw_batch_map, dict):
                    for raw_index, raw_id in raw_batch_map.items():
                        if str(raw_id).isdigit():
                            batch_map[str(raw_index)] = int(raw_id)
            if len(cargo_ids) < expected_count:
                issues.append(f"session_cargo_ids_expected_at_least_{expected_count}_got_{len(cargo_ids)}")
            if len(batch_map) < expected_count:
                issues.append(
                    f"session_cargo_batch_map_expected_at_least_{expected_count}_got_{len(batch_map)}"
                )
            cargos = cargos_by_ids(db, new_cargo_ids | cargo_ids)
            for item_index, item_expect in enumerate(expect.get("batch_items") or [], 1):
                cargo_id = batch_map.get(str(item_index))
                if cargo_id is None:
                    issues.append(f"batch_{item_index}_cargo_id_missing")
                    continue
                item_cargo = cargos.get(cargo_id) or db.get(Cargo, cargo_id)
                if item_cargo is None:
                    issues.append(f"batch_{item_index}_cargo_missing_for_id_{cargo_id}")
                    continue
                _assert_cargo_fields(
                    item_cargo,
                    item_expect,
                    issues,
                    prefix=f"batch_{item_index}_cargo",
                )
        elif cargo is None:
            issues.append("cargo_missing")
        else:
            _assert_cargo_fields(cargo, expect, issues)
            expected_from_address = comparable_address_fragment(expect.get("from_address_contains"))
            actual_from_address = comparable_address_fragment(cargo.from_address)
            if expected_from_address and expected_from_address not in actual_from_address:
                issues.append(
                    f"cargo_from_address_expected_contains_{expected_from_address}_got_{cargo.from_address}"
                )
            if (
                not expect.get("from_city")
                and invented_ambiguous_origin_city(
                    cargo.from_city,
                    expect.get("from_address_contains"),
                    case.get("text", ""),
                )
            ):
                issues.append(
                    f"ambiguous_origin_city_invented:from_city={cargo.from_city}_from_address={cargo.from_address}"
                )
            if expect.get("status") and cargo.status != expect["status"]:
                issues.append(f"cargo_status_expected_{expect['status']}_got_{cargo.status}")
            if message.classification in {"cargo", "update"} and (
                cargo_capacity_reason := capacity_conflict_reason(
                    {
                        "truck_length": cargo.truck_length_required,
                        "weight_ton": cargo.weight_ton,
                    }
                )
            ):
                if not any(reason.startswith("capacity_conflict:") for reason in ai_reasons):
                    warnings.append(f"cargo_capacity_conflict_not_flagged:{cargo_capacity_reason}")
            if expected_to_city := expect.get("to_city"):
                if stale_addresses := stale_destination_addresses(
                    {"to_address": cargo.to_address}, expected_to_city
                ):
                    issues.append(f"stale_destination_address_in_cargo:{'|'.join(stale_addresses)}")
            if origin_leaks := origin_leaked_destination_addresses(
                {
                    "from_city": cargo.from_city,
                    "from_address": cargo.from_address,
                    "to_city": cargo.to_city,
                    "to_address": cargo.to_address,
                }
            ):
                issues.append(f"origin_leaked_destination_address_in_cargo:{'|'.join(origin_leaks)}")
            if cargo_dirty := has_dirty_location(
                {
                    "from_city": cargo.from_city,
                    "from_address": cargo.from_address,
                    "to_city": cargo.to_city,
                    "to_address": cargo.to_address,
                }
            ):
                issues.append(f"dirty_location_in_cargo:{'|'.join(cargo_dirty)}")
            reference_key = case.get("reference_key")
            context = runtime_context.setdefault(reference_key, {}) if reference_key else {}
            if expect.get("same_entity"):
                expected_id = context.get("cargo_id")
                if expected_id and cargo.id != expected_id:
                    issues.append(f"cargo_id_changed_expected_{expected_id}_got_{cargo.id}")
                if not expected_id:
                    issues.append("cargo_reference_missing_previous_id")
            else:
                context["cargo_id"] = cargo.id

    if entity == "driver":
        if vehicle is None:
            issues.append("vehicle_missing")
        else:
            vehicle_expect = {**expect, "_text": case.get("text", "")}
            _assert_vehicle_fields(vehicle, vehicle_expect, issues)
            if message.classification in {"driver", "update"} and (
                vehicle_capacity_reason := capacity_conflict_reason(
                    {
                        "truck_length": vehicle.truck_length,
                        "capacity_ton": vehicle.capacity_ton,
                    }
                )
            ):
                if not any(reason.startswith("capacity_conflict:") for reason in ai_reasons):
                    warnings.append(f"vehicle_capacity_conflict_not_flagged:{vehicle_capacity_reason}")
            if expected_to_city := expect.get("to_city"):
                if stale_addresses := stale_destination_addresses(
                    {"target_address": vehicle.target_address}, expected_to_city
                ):
                    issues.append(f"stale_destination_address_in_vehicle:{'|'.join(stale_addresses)}")
            if origin_leaks := origin_leaked_destination_addresses(
                {
                    "from_city": vehicle.current_city,
                    "from_address": vehicle.current_address,
                    "to_city": vehicle.target_city,
                    "to_address": vehicle.target_address,
                }
            ):
                issues.append(f"origin_leaked_destination_address_in_vehicle:{'|'.join(origin_leaks)}")
            if vehicle_dirty := has_dirty_location(
                {
                    "from_city": vehicle.current_city,
                    "from_address": vehicle.current_address,
                    "to_city": vehicle.target_city,
                    "to_address": vehicle.target_address,
                }
            ):
                issues.append(f"dirty_location_in_vehicle:{'|'.join(vehicle_dirty)}")
            reference_key = case.get("reference_key")
            context = runtime_context.setdefault(reference_key, {}) if reference_key else {}
            if expect.get("same_entity"):
                expected_id = context.get("vehicle_id")
                if expected_id and vehicle.id != expected_id:
                    issues.append(f"vehicle_id_changed_expected_{expected_id}_got_{vehicle.id}")
                if not expected_id:
                    issues.append("vehicle_reference_missing_previous_id")
            else:
                context["vehicle_id"] = vehicle.id

    return {
        "ok": not issues,
        "issues": issues,
        "warnings": warnings,
        "index": case["index"],
        "code": case["code"],
        "reference_key": case.get("reference_key"),
        "external_msg_id": external_msg_id,
        "customer_id": customer.id,
        "customer_name": customer.name,
        "text": case["text"],
        "expect": expect,
        "message_management_found": item is not None,
        "business_card_count": len(cards),
        "business_cards": cards,
        "classification": message.classification,
        "parse_source": parse_source,
        "parsed_result": decimal_safe(message.parsed_result or {}),
        "parsing_meta": decimal_safe(message.parsing_meta or {}),
        "session": decimal_safe(
            {
                "id": session.id,
                "type": session.session_type,
                "status": session.status,
                "state": session.state,
            }
            if session
            else None
        ),
        "cargo": decimal_safe(
            {
                "id": cargo.id,
                "status": cargo.status,
                "from_city": cargo.from_city,
                "from_address": cargo.from_address,
                "to_city": cargo.to_city,
                "to_address": cargo.to_address,
                "goods_name": cargo.goods_name,
                "weight_ton": cargo.weight_ton,
                "truck_type_required": cargo.truck_type_required,
                "truck_length_required": cargo.truck_length_required,
                "updated_at": cargo.updated_at,
            }
            if cargo
            else None
        ),
        "vehicle": decimal_safe(
            {
                "id": vehicle.id,
                "status": vehicle.status,
                "plate_number": vehicle.plate_number,
                "current_city": vehicle.current_city,
                "current_address": vehicle.current_address,
                "target_city": vehicle.target_city,
                "target_address": vehicle.target_address,
                "truck_type": vehicle.truck_type,
                "truck_length": vehicle.truck_length,
                "capacity_ton": vehicle.capacity_ton,
                "updated_at": vehicle.updated_at,
            }
            if vehicle
            else None
        ),
    }


def configure_side_effects() -> None:
    import app.services.message_ingest as message_ingest_module

    message_ingest_module.redis_client = NoopRedis()
    message_ingest_module.celery_app = NoopCelery()


def scoped_audit_customer_ids(db) -> list[int]:
    with AUDIT_CUSTOMER_ID_LOCK:
        cached_ids = sorted(AUDIT_CUSTOMER_ID_CACHE)
    if cached_ids:
        return cached_ids
    return list(
        db.scalars(
            select(Customer.id).where(Customer.wecom_external_userid.like(f"{SIM_TAG}%"))
        ).all()
    )


def configure_audit_scoped_matching(candidate_window: int) -> None:
    original_match_cargo = MatchingService.match_cargo
    original_match_vehicle = MatchingService.match_vehicle

    def audit_match_cargo(
        self: MatchingService,
        cargo_id: int,
        *,
        commit: bool = True,
    ) -> dict[str, int]:
        cargo = self.db.get(Cargo, cargo_id)
        if cargo is None:
            return {"created": 0, "updated": 0, "skipped": 0}
        customer = self.db.get(Customer, cargo.customer_id) if cargo.customer_id else None
        if not customer or not str(customer.wecom_external_userid or "").startswith(SIM_TAG):
            return original_match_cargo(self, cargo_id, commit=commit)
        audit_customer_ids = scoped_audit_customer_ids(self.db)
        if not audit_customer_ids:
            return {"created": 0, "updated": 0, "skipped": 0}
        driver_ids = self.db.scalars(
            select(Driver.id).where(Driver.customer_id.in_(audit_customer_ids))
        ).all()
        if not driver_ids:
            return {"created": 0, "updated": 0, "skipped": 0}
        vehicle_stmt = (
            select(Vehicle.id)
            .where(Vehicle.driver_id.in_(driver_ids))
            .order_by(Vehicle.id.desc())
        )
        if candidate_window > 0:
            vehicle_stmt = vehicle_stmt.limit(candidate_window)
        vehicle_ids = self.db.scalars(vehicle_stmt).all()
        if not vehicle_ids:
            return {"created": 0, "updated": 0, "skipped": 0}
        original_scalars = self.db.scalars

        def scoped_scalars(statement, *args, **kwargs):
            text = str(statement)
            if "FROM vehicles" in text and "vehicles.status" in text:
                statement = statement.where(Vehicle.id.in_(vehicle_ids))
            return original_scalars(statement, *args, **kwargs)

        self.db.scalars = scoped_scalars  # type: ignore[method-assign]
        try:
            return original_match_cargo(self, cargo_id, commit=commit)
        finally:
            self.db.scalars = original_scalars  # type: ignore[method-assign]

    def audit_match_vehicle(
        self: MatchingService,
        vehicle_id: int,
        *,
        commit: bool = True,
    ) -> dict[str, int]:
        vehicle = self.db.get(Vehicle, vehicle_id)
        if vehicle is None or not vehicle.driver:
            return {"created": 0, "updated": 0, "skipped": 0}
        customer = self.db.get(Customer, vehicle.driver.customer_id) if vehicle.driver.customer_id else None
        if not customer or not str(customer.wecom_external_userid or "").startswith(SIM_TAG):
            return original_match_vehicle(self, vehicle_id, commit=commit)
        audit_customer_ids = scoped_audit_customer_ids(self.db)
        if not audit_customer_ids:
            return {"created": 0, "updated": 0, "skipped": 0}
        cargo_stmt = (
            select(Cargo.id)
            .where(Cargo.customer_id.in_(audit_customer_ids))
            .order_by(Cargo.id.desc())
        )
        if candidate_window > 0:
            cargo_stmt = cargo_stmt.limit(candidate_window)
        cargo_ids = self.db.scalars(cargo_stmt).all()
        if not cargo_ids:
            return {"created": 0, "updated": 0, "skipped": 0}
        original_scalars = self.db.scalars

        def scoped_scalars(statement, *args, **kwargs):
            text = str(statement)
            if "FROM cargo" in text and "cargo.status" in text:
                statement = statement.where(Cargo.id.in_(cargo_ids))
            return original_scalars(statement, *args, **kwargs)

        self.db.scalars = scoped_scalars  # type: ignore[method-assign]
        try:
            return original_match_vehicle(self, vehicle_id, commit=commit)
        finally:
            self.db.scalars = original_scalars  # type: ignore[method-assign]

    MatchingService.match_cargo = audit_match_cargo  # type: ignore[method-assign]
    MatchingService.match_vehicle = audit_match_vehicle  # type: ignore[method-assign]


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_existing_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def restore_runtime_context(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    context: dict[str, dict[str, Any]] = {}
    for row in sorted(rows, key=lambda item: int(item.get("index") or 0)):
        if not row.get("ok"):
            continue
        reference_key = row.get("reference_key")
        if not reference_key:
            continue
        item_context = context.setdefault(str(reference_key), {})
        cargo = row.get("cargo") or {}
        if cargo.get("id"):
            item_context["cargo_id"] = int(cargo["id"])
        vehicle = row.get("vehicle") or {}
        if vehicle.get("id"):
            item_context["vehicle_id"] = int(vehicle["id"])
    return context


def grouped_cases(cases: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for case in cases:
        key = str(case.get("reference_key") or f"case_{case['index']}")
        groups.setdefault(key, []).append(case)
    return sorted(groups.values(), key=lambda group: int(group[0]["index"]))


def _is_sqlite_locked(exc: OperationalError) -> bool:
    return "database is locked" in str(exc).lower()


def process_single_case(
    case: dict[str, Any],
    runtime_context: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    with SessionLocal() as db:
        ingest = MessageIngestService(db)
        customer = make_customer(
            db,
            case["external_userid"],
            case["customer_name"],
            customer_type="unknown",
        )
        before_ids = customer_entity_ids(db, customer.id)
        external_msg_id = f"{SIM_TAG}_{case['index']:05d}_{case['code']}"
        message = ingest.ingest_message(
            external_userid=customer.wecom_external_userid,
            open_kfid=customer.wecom_open_kfid,
            external_msg_id=external_msg_id,
            msg_type="text",
            content=case["text"],
            raw_payload={
                "simulation_tag": SIM_TAG,
                "audit_index": case["index"],
                "code": case["code"],
                "expect": case["expect"],
            },
        )
        if message and _existing_message_needs_reprocess(db, message, case["expect"]):
            ReprocessService(db).reprocess_messages(limit=1, message_ids=[message.id])
            db.refresh(message)
        return validate_case(
            db,
            case=case,
            customer=customer,
            message=message,
            before_ids=before_ids,
            runtime_context=runtime_context,
        )


def _existing_message_needs_reprocess(db, message: Message, expect: dict[str, Any]) -> bool:
    if expect.get("same_entity") and message.classification == "update":
        return True
    if expect.get("entity") not in {"cargo", "driver"}:
        return False
    if message.classification not in {"cargo", "driver", "mixed"}:
        return False
    sessions = related_message_sessions(db, message.customer_id or 0, message)
    if not sessions:
        return True
    expected_type = "cargo" if expect.get("entity") == "cargo" else "driver"
    for session in sessions:
        if session.session_type != expected_type:
            continue
        state = session.state or {}
        if expected_type == "cargo" and (
            state.get("_cargo_id")
            or state.get("_cargo_ids")
            or state.get("_cargo_id_by_batch_item")
        ):
            return False
        if expected_type == "driver" and (
            state.get("_vehicle_id")
            or state.get("_vehicle_ids")
            or state.get("_vehicle_id_by_batch_item")
        ):
            return False
    return True


def process_case_group(group: list[dict[str, Any]]) -> list[dict[str, Any]]:
    runtime_context: dict[str, dict[str, Any]] = {}
    group_rows: list[dict[str, Any]] = []
    for case in group:
        for attempt in range(6):
            try:
                group_rows.append(process_single_case(case, runtime_context))
                break
            except OperationalError as exc:
                if not _is_sqlite_locked(exc) or attempt >= 5:
                    raise
                time.sleep(0.5 * (attempt + 1))
        else:
            raise RuntimeError(
                f"case {case['index']} failed after sqlite lock retries"
            )
    return group_rows


def should_prewarm_ai(case: dict[str, Any]) -> bool:
    expect = case.get("expect") or {}
    if not expect.get("expect_ai"):
        return False
    return not expect.get("same_entity") and case.get("code") in {
        "cargo_create_messy",
        "driver_create_messy",
        "standalone_ambiguous_cargo",
        "standalone_messy_driver",
    }


def prewarm_ai_case(case: dict[str, Any]) -> dict[str, Any]:
    with SessionLocal() as db:
        customer = make_customer(
            db,
            f"{case['external_userid']}_prewarm",
            f"{case['customer_name']}-预热",
            customer_type="unknown",
        )
        understanding = ContextualUnderstandingService(db)
        result = understanding.understand(customer.id, case["text"])
        return {
            "index": case["index"],
            "code": case["code"],
            "classification": result.classification,
            "parse_source": str((result.meta or {}).get("parse_source") or ""),
        }


def prewarm_ai_cache(cases: list[dict[str, Any]], workers: int, progress_every: int) -> dict[str, Any]:
    targets = [case for case in cases if should_prewarm_ai(case)]
    summary = {
        "attempted": len(targets),
        "ok": 0,
        "failed": 0,
        "parse_sources": Counter(),
        "first_failures": [],
    }
    if not targets:
        return summary
    with ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
        futures = [executor.submit(prewarm_ai_case, case) for case in targets]
        for future in as_completed(futures):
            try:
                item = future.result()
            except Exception as exc:  # noqa: BLE001 - audit report needs the raw failure.
                summary["failed"] += 1
                if len(summary["first_failures"]) < 20:
                    summary["first_failures"].append(str(exc))
            else:
                summary["ok"] += 1
                summary["parse_sources"][item["parse_source"] or "missing"] += 1
            processed = summary["ok"] + summary["failed"]
            if processed % max(progress_every, 1) == 0 or processed == len(targets):
                print(
                    json.dumps(
                        {
                            "prewarm_progress": processed,
                            "prewarm_total": len(targets),
                            "ok": summary["ok"],
                            "failed": summary["failed"],
                            "deepseek_live": summary["parse_sources"]["deepseek_live"],
                            "deepseek_cache": summary["parse_sources"]["deepseek_cache"],
                        },
                        ensure_ascii=False,
                    ),
                    flush=True,
                )
    summary["parse_sources"] = dict(summary["parse_sources"])
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 5000+ nonstandard message-management audits.")
    parser.add_argument("--count", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=20260703)
    parser.add_argument("--use-ai-cache", action="store_true")
    parser.add_argument("--prewarm-ai-cache", action="store_true")
    parser.add_argument("--prewarm-workers", type=int, default=6)
    parser.add_argument("--keep-queues", action="store_true")
    parser.add_argument(
        "--resume-run-id",
        help="Reuse an existing audit run id/SIM_TAG, for example 20260704_050616.",
    )
    parser.add_argument(
        "--resume-from-index",
        type=int,
        default=1,
        help="Start processing at this generated case index when resuming.",
    )
    parser.add_argument(
        "--append-rows",
        action="store_true",
        help="Append to the existing rows file instead of truncating it.",
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Skip creating a database backup for resumed/local audit runs.",
    )
    parser.add_argument(
        "--global-matching",
        action="store_true",
        help="Allow audit messages to match against the whole historical database.",
    )
    parser.add_argument(
        "--matching-candidate-window",
        type=int,
        default=300,
        help="Limit scoped audit matching to the most recent N cargo/vehicle candidates; <=0 keeps all scoped audit candidates.",
    )
    parser.add_argument("--progress-every", type=int, default=100)
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Parallel independent customer threads; each reference chain stays sequential.",
    )
    args = parser.parse_args()

    if args.resume_run_id:
        configure_run_id(args.resume_run_id)

    if args.count < 5000:
        print(f"WARNING: requested count {args.count}; user target is at least 5000.")
    settings.ai_cache_enabled = bool(args.use_ai_cache or args.prewarm_ai_cache)
    if not args.keep_queues:
        configure_side_effects()
    if not args.global_matching:
        configure_audit_scoped_matching(args.matching_candidate_window)

    init_db()
    backup_path = None if args.no_backup else backup_database()
    cases = generate_cases(args.count, args.seed)
    if args.resume_from_index > 1:
        cases = [case for case in cases if int(case["index"]) >= args.resume_from_index]
    prewarm_summary: dict[str, Any] | None = None
    if args.prewarm_ai_cache:
        prewarm_summary = prewarm_ai_cache(
            cases,
            workers=args.prewarm_workers,
            progress_every=args.progress_every,
        )
    runtime_context: dict[str, dict[str, Any]] = {}
    rows: list[dict[str, Any]] = []
    counters: Counter[str] = Counter()
    failure_codes: Counter[str] = Counter()
    warning_codes: Counter[str] = Counter()
    ROWS_PATH.parent.mkdir(parents=True, exist_ok=True)
    existing_rows: list[dict[str, Any]] = []
    if args.append_rows:
        existing_rows = load_existing_rows(ROWS_PATH)
        existing_indices = {
            int(row["index"])
            for row in existing_rows
            if str(row.get("index") or "").isdigit()
        }
        complete_reference_keys: set[str] = set()
        for group in grouped_cases(cases):
            group_indices = {int(case["index"]) for case in group}
            if group_indices and group_indices.issubset(existing_indices):
                complete_reference_keys.add(str(group[0].get("reference_key") or ""))
        existing_rows = [
            row
            for row in existing_rows
            if str(row.get("reference_key") or "") in complete_reference_keys
        ]
        runtime_context = restore_runtime_context(existing_rows)
        cases = [
            case
            for case in cases
            if str(case.get("reference_key") or "") not in complete_reference_keys
        ]
        for row in existing_rows:
            rows.append(row)
            counters["ok" if row.get("ok") else "failed"] += 1
            counters[f"classification:{row.get('classification')}"] += 1
            counters[f"parse_source:{row.get('parse_source') or 'missing'}"] += 1
            for issue in row.get("issues") or []:
                failure_codes[str(issue).split(":", 1)[0]] += 1
            for warning in row.get("warnings") or []:
                warning_codes[str(warning).split(":", 1)[0]] += 1
        with ROWS_PATH.open("w", encoding="utf-8") as handle:
            for row in existing_rows:
                handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
    else:
        ROWS_PATH.write_text("", encoding="utf-8")

    with SessionLocal() as db:
        before = count_rows(db)
    started_at = time.perf_counter()

    def record_row(row: dict[str, Any]) -> None:
        rows.append(row)
        counters["ok" if row["ok"] else "failed"] += 1
        counters[f"classification:{row['classification']}"] += 1
        counters[f"parse_source:{row['parse_source'] or 'missing'}"] += 1
        for issue in row["issues"]:
            failure_codes[issue.split(":", 1)[0]] += 1
        for warning in row["warnings"]:
            warning_codes[warning.split(":", 1)[0]] += 1
        with ROWS_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    if args.workers <= 1:
        with SessionLocal() as db:
            ingest = MessageIngestService(db)
            for case in cases:
                customer = make_customer(
                    db,
                    case["external_userid"],
                    case["customer_name"],
                    customer_type="unknown",
                )
                before_ids = customer_entity_ids(db, customer.id)
                external_msg_id = f"{SIM_TAG}_{case['index']:05d}_{case['code']}"
                message = ingest.ingest_message(
                    external_userid=customer.wecom_external_userid,
                    open_kfid=customer.wecom_open_kfid,
                    external_msg_id=external_msg_id,
                    msg_type="text",
                    content=case["text"],
                    raw_payload={
                        "simulation_tag": SIM_TAG,
                        "audit_index": case["index"],
                        "code": case["code"],
                        "expect": case["expect"],
                    },
                )
                if message and _existing_message_needs_reprocess(db, message, case["expect"]):
                    ReprocessService(db).reprocess_messages(limit=1, message_ids=[message.id])
                    db.refresh(message)
                row = validate_case(
                    db,
                    case=case,
                    customer=customer,
                    message=message,
                    before_ids=before_ids,
                    runtime_context=runtime_context,
                )
                record_row(row)
                if case["index"] % args.progress_every == 0 or case["index"] == args.count:
                    print(
                        json.dumps(
                            {
                                "progress": case["index"],
                                "total": args.count,
                                "ok": counters["ok"],
                                "failed": counters["failed"],
                                "deepseek_live": counters["parse_source:deepseek_live"],
                                "deepseek_cache": counters["parse_source:deepseek_cache"],
                                "resumed_existing_rows": len(existing_rows),
                            },
                            ensure_ascii=False,
                        ),
                        flush=True,
                    )
    else:
        lock = Lock()
        processed = 0
        last_progress_bucket = 0
        groups = grouped_cases(cases)
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
            futures = [executor.submit(process_case_group, group) for group in groups]
            for future in as_completed(futures):
                group_rows = future.result()
                with lock:
                    for row in sorted(group_rows, key=lambda item: int(item["index"])):
                        record_row(row)
                    processed += len(group_rows)
                    progress_bucket = processed // max(args.progress_every, 1)
                    current_index = max(int(row["index"]) for row in group_rows)
                    if progress_bucket > last_progress_bucket or processed == len(cases):
                        last_progress_bucket = progress_bucket
                        print(
                            json.dumps(
                                {
                                    "progress": processed,
                                    "total": args.count,
                                    "latest_index": current_index,
                                    "ok": counters["ok"],
                                    "failed": counters["failed"],
                                    "deepseek_live": counters["parse_source:deepseek_live"],
                                    "deepseek_cache": counters["parse_source:deepseek_cache"],
                                    "workers": args.workers,
                                    "resumed_existing_rows": len(existing_rows),
                                },
                                ensure_ascii=False,
                            ),
                            flush=True,
                        )

    with SessionLocal() as db:
        after = count_rows(db)
    elapsed_seconds = round(time.perf_counter() - started_at, 3)
    failed = int(counters["failed"])
    actual_count = len(rows)
    ok_count = int(counters["ok"])
    failure_rate = round((failed / actual_count) * 100, 4) if actual_count else 0
    throughput_per_second = round(actual_count / elapsed_seconds, 2) if elapsed_seconds > 0 else actual_count

    summary = {
        "tag": SIM_TAG,
        "generated_at": datetime.now(UTC).isoformat(),
        "database_url": settings.database_url,
        "backup_path": backup_path,
        "requested_count": args.count,
        "actual_count": actual_count,
        "processed_this_run": len(cases),
        "elapsed_seconds": elapsed_seconds,
        "throughput_per_second": throughput_per_second,
        "ok_count": ok_count,
        "failed_count": failed,
        "failure_rate_percent": failure_rate,
        "resume_run_id": args.resume_run_id,
        "resume_from_index": args.resume_from_index,
        "resumed_existing_rows": len(existing_rows),
        "ai_provider": settings.ai_provider,
        "ai_model": settings.ai_model,
        "ai_cache_enabled": settings.ai_cache_enabled,
        "workers": args.workers,
        "prewarm_ai_cache": bool(args.prewarm_ai_cache),
        "prewarm_workers": args.prewarm_workers,
        "prewarm_summary": prewarm_summary,
        "queue_side_effects": "enabled" if args.keep_queues else "disabled_for_deterministic_audit",
        "matching_scope": "global" if args.global_matching else "current_audit_tag",
        "matching_candidate_window": (
            None if args.global_matching or args.matching_candidate_window <= 0 else args.matching_candidate_window
        ),
        "counters": dict(counters),
        "failure_codes": dict(failure_codes),
        "warning_codes": dict(warning_codes),
        "count_before": before,
        "count_after": after,
        "count_delta": {key: after.get(key, 0) - before.get(key, 0) for key in sorted(after)},
        "rows_path": str(ROWS_PATH),
        "latest_rows_path": str(LATEST_ROWS_PATH),
        "first_failures": [row for row in rows if not row["ok"]][:100],
        "notes": [
            "Every generated message is ingested through MessageIngestService.",
            "Every row is read back through the message-management list_messages endpoint by external_msg_id.",
            "A business-card verdict is computed from the same parsed_result fields used by MessagesView.vue.",
            "DeepSeek live calls are counted by parse_source=deepseek_live.",
        ],
    }
    write_json(REPORT_PATH, summary)
    write_json(LATEST_REPORT_PATH, summary)
    shutil.copy2(ROWS_PATH, LATEST_ROWS_PATH)
    print(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
    print(f"REPORT={REPORT_PATH}")
    print(f"ROWS={ROWS_PATH}")


if __name__ == "__main__":
    main()
