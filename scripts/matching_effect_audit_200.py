from __future__ import annotations

import json
import random
import sys
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db.session import SessionLocal, init_db
from app.models import Cargo, Customer, Driver, MatchRecord, Message, Vehicle
from app.services.matching_service import MatchingService, MIN_RECOMMEND_SCORE
from app.services.message_ingest import MessageIngestService


RUN_ID = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
SIM_TAG = f"SIM_MATCH_AUDIT_{RUN_ID}"
OPEN_KFID = f"wkf_match_audit_{RUN_ID}"
REPORT_PATH = Path(f"data/matching_effect_audit_200_{RUN_ID}.json")
LATEST_REPORT_PATH = Path("data/matching_effect_audit_200_latest.json")

CITY_PAIRS = [
    ("临汾", "郑州"),
    ("太原", "上海"),
    ("侯马", "西安"),
    ("铜川", "运城"),
    ("渭南", "西安"),
    ("广州", "深圳"),
    ("杭州", "宁波"),
    ("南京", "合肥"),
    ("晋城", "郑州"),
    ("济南", "青岛"),
]
GOODS = ["钢卷", "日化", "木托盘", "冷货", "设备", "水果", "钢板料", "破碎料", "卷子", "矿泉水"]
TRUCK_TYPES = ["高栏", "厢车", "冷藏", "低板", "栏板", "平板"]
LENGTHS = ["4.2米", "6.8米", "9.6米", "13米", "17.5米"]
WEIGHTS = [8, 10, 13, 18, 20, 28, 30, 35, 50, 60]


def decimal_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [decimal_safe(item) for item in value]
    if isinstance(value, dict):
        return {key: decimal_safe(item) for key, item in value.items()}
    return value


def make_customer(db, external_userid: str, name: str, customer_type: str) -> Customer:
    customer = Customer(
        customer_type=customer_type,
        name=name,
        wecom_external_userid=external_userid,
        wecom_open_kfid=OPEN_KFID,
        source_channel="matching_effect_audit",
        tags=[SIM_TAG],
        common_routes=[],
        remark=f"{SIM_TAG} matching effect audit",
    )
    db.add(customer)
    db.flush()
    return customer


def cargo_text(index: int, pair: tuple[str, str], goods: str, weight: int, truck: str, length: str) -> str:
    origin, destination = pair
    templates = [
        f"老板别发群，货在{origin}南那个库，{weight}来吨{goods}，到{destination}，{length}{truck}能装今天就排",
        f"帮我挂一下；{origin}厂门口 {goods}{weight}吨 去{destination}，要{truck}{length}，电话晚点补",
        f"不是广告哈，{origin}这边有一票{goods}，{weight}吨上下，先奔{destination}，{length}{truck}",
        f"{origin}到{destination} {goods} {weight}吨 {truck}{length}，急一点，别太机械回复",
    ]
    return templates[index % len(templates)]


def driver_text(
    index: int,
    pair: tuple[str, str],
    truck: str,
    length: str,
    capacity: int,
    plate: str,
    *,
    mismatch: str | None = None,
) -> str:
    origin, destination = pair
    driver_truck = truck
    driver_length = length
    driver_capacity = capacity
    driver_destination = destination
    if mismatch == "truck":
        driver_truck = "冷藏" if truck != "冷藏" else "平板"
    elif mismatch == "length":
        driver_length = "4.2米" if length != "4.2米" else "6.8米"
    elif mismatch == "capacity":
        driver_capacity = max(5, capacity - 10)
    elif mismatch == "route":
        driver_destination = "乌鲁木齐" if destination != "乌鲁木齐" else "广州"
    templates = [
        f"{plate} 刚卸完在{origin}，{driver_length}{driver_truck}，能去{driver_destination}，载重{driver_capacity}左右，师傅好说话",
        f"车在{origin}高速口，{driver_truck}{driver_length}，找{driver_destination}方向货，{driver_capacity}吨以内都能聊",
        f"司机说现在{origin}，{plate}，{driver_length}{driver_truck}，去{driver_destination}都行，装{driver_capacity}吨没问题",
        f"{origin}这边空车 {driver_length}{driver_truck} {plate}，最好{driver_destination}方向，载重{driver_capacity}",
    ]
    return templates[index % len(templates)]


def random_plate(index: int) -> str:
    provinces = ["晋", "陕", "豫", "鲁", "苏", "浙", "粤"]
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    return f"{provinces[index % len(provinces)]}{letters[index % len(letters)]}{index:05d}"


def generated_specs(count_pairs: int, seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    specs = []
    for index in range(1, count_pairs + 1):
        pair = rng.choice(CITY_PAIRS)
        goods = rng.choice(GOODS)
        weight = rng.choice(WEIGHTS)
        truck = rng.choice(TRUCK_TYPES)
        length = rng.choice(LENGTHS)
        mismatch = None
        if index % 10 == 0:
            mismatch = rng.choice(["truck", "length", "capacity", "route"])
        specs.append(
            {
                "pair_index": index,
                "pair": pair,
                "goods": goods,
                "weight": weight,
                "truck": truck,
                "length": length,
                "capacity": weight + rng.choice([0, 3, 5, 8, 10]),
                "mismatch": mismatch,
            }
        )
    return specs


def entity_ids_for_customer(db, customer_id: int) -> tuple[list[Cargo], list[Vehicle]]:
    cargos = db.scalars(
        select(Cargo).where(Cargo.customer_id == customer_id).order_by(Cargo.id.asc())
    ).all()
    vehicles = db.scalars(
        select(Vehicle)
        .join(Driver, Vehicle.driver_id == Driver.id)
        .where(Driver.customer_id == customer_id)
        .order_by(Vehicle.id.asc())
    ).all()
    return list(cargos), list(vehicles)


def run(count_messages: int = 200, seed: int = 2026070402) -> dict[str, Any]:
    if count_messages % 2 != 0:
        raise ValueError("count_messages must be even so cargo/driver pairs stay balanced")
    pair_count = count_messages // 2
    init_db()
    specs = generated_specs(pair_count, seed)
    rows: list[dict[str, Any]] = []
    cargo_ids: list[int] = []
    vehicle_ids: list[int] = []
    expected_pairs: list[dict[str, Any]] = []

    original_match_cargo = MatchingService.match_cargo
    original_match_vehicle = MatchingService.match_vehicle

    def skip_auto_match(self: MatchingService, *_args, **_kwargs) -> dict[str, int]:
        return {"created": 0, "updated": 0, "skipped": 0}

    MatchingService.match_cargo = skip_auto_match  # type: ignore[method-assign]
    MatchingService.match_vehicle = skip_auto_match  # type: ignore[method-assign]

    with SessionLocal() as db:
        ingest = MessageIngestService(db)
        before_match_ids = set(db.scalars(select(MatchRecord.id)).all())
        for spec in specs:
            pair_index = int(spec["pair_index"])
            cargo_customer = make_customer(
                db,
                f"{SIM_TAG}_cargo_{pair_index:03d}",
                f"匹配货主-{pair_index:03d}",
                "cargo_owner",
            )
            driver_customer = make_customer(
                db,
                f"{SIM_TAG}_driver_{pair_index:03d}",
                f"匹配司机-{pair_index:03d}",
                "driver",
            )
            cargo_message = ingest.ingest_message(
                external_userid=cargo_customer.wecom_external_userid,
                open_kfid=cargo_customer.wecom_open_kfid,
                external_msg_id=f"{SIM_TAG}_{pair_index:03d}_cargo",
                msg_type="text",
                content=cargo_text(
                    pair_index,
                    spec["pair"],
                    spec["goods"],
                    spec["weight"],
                    spec["truck"],
                    spec["length"],
                ),
                raw_payload={"simulation_tag": SIM_TAG, "pair_index": pair_index, "side": "cargo"},
            )
            driver_message = ingest.ingest_message(
                external_userid=driver_customer.wecom_external_userid,
                open_kfid=driver_customer.wecom_open_kfid,
                external_msg_id=f"{SIM_TAG}_{pair_index:03d}_driver",
                msg_type="text",
                content=driver_text(
                    pair_index,
                    spec["pair"],
                    spec["truck"],
                    spec["length"],
                    spec["capacity"],
                    random_plate(pair_index),
                    mismatch=spec["mismatch"],
                ),
                raw_payload={"simulation_tag": SIM_TAG, "pair_index": pair_index, "side": "driver"},
            )
            cargos, _ = entity_ids_for_customer(db, cargo_customer.id)
            _, vehicles = entity_ids_for_customer(db, driver_customer.id)
            cargo = cargos[-1] if cargos else None
            vehicle = vehicles[-1] if vehicles else None
            if cargo:
                cargo.remark = f"{SIM_TAG} pair={pair_index:03d}"
                cargo_ids.append(cargo.id)
            if vehicle:
                vehicle.remark = f"{SIM_TAG} pair={pair_index:03d}"
                vehicle_ids.append(vehicle.id)
            db.commit()
            expected_pairs.append(
                {
                    "pair_index": pair_index,
                    "cargo_id": cargo.id if cargo else None,
                    "vehicle_id": vehicle.id if vehicle else None,
                    "expected_match": spec["mismatch"] is None,
                    "mismatch": spec["mismatch"],
                    "route": f"{spec['pair'][0]}->{spec['pair'][1]}",
                    "truck": spec["truck"],
                    "length": spec["length"],
                    "weight": spec["weight"],
                    "capacity": spec["capacity"],
                }
            )
            rows.extend(
                [
                    {
                        "pair_index": pair_index,
                        "side": "cargo",
                        "message_id": cargo_message.id,
                        "classification": cargo_message.classification,
                        "parsed_result": decimal_safe(cargo_message.parsed_result or {}),
                        "entity_id": cargo.id if cargo else None,
                    },
                    {
                        "pair_index": pair_index,
                        "side": "driver",
                        "message_id": driver_message.id,
                        "classification": driver_message.classification,
                        "parsed_result": decimal_safe(driver_message.parsed_result or {}),
                        "entity_id": vehicle.id if vehicle else None,
                    },
                ]
            )

        MatchingService.match_cargo = original_match_cargo  # type: ignore[method-assign]
        MatchingService.match_vehicle = original_match_vehicle  # type: ignore[method-assign]
        matcher = MatchingService(db)
        match_created = 0
        match_updated = 0
        match_skipped = 0
        for cargo_id in cargo_ids:
            cargo = db.get(Cargo, cargo_id)
            if cargo is None:
                continue
            best_score = 0
            for vehicle_id in vehicle_ids:
                vehicle = db.get(Vehicle, vehicle_id)
                if vehicle is None:
                    continue
                score, reason, details = matcher._score(cargo, vehicle)
                gates = details.get("recommendation_gates") or {}
                if gates.get("hard_block"):
                    match_skipped += 1
                    continue
                if score < MIN_RECOMMEND_SCORE:
                    match_skipped += 1
                    continue
                existing = matcher._get_record(cargo.id, vehicle.id)
                if existing:
                    matcher._refresh_recommended_record(existing, score, reason, details)
                    match_updated += 1
                else:
                    db.add(
                        MatchRecord(
                            cargo_id=cargo.id,
                            vehicle_id=vehicle.id,
                            score=Decimal(str(score)),
                            status="recommended",
                            reason=reason,
                            details=details,
                        )
                    )
                    match_created += 1
                best_score = max(best_score, score)
            if best_score >= MIN_RECOMMEND_SCORE and cargo.status == "pending_match":
                cargo.status = "matched"
        db.commit()

        sim_matches = db.scalars(
            select(MatchRecord)
            .where(
                MatchRecord.cargo_id.in_(cargo_ids),
                MatchRecord.vehicle_id.in_(vehicle_ids),
            )
            .order_by(MatchRecord.score.desc(), MatchRecord.id.asc())
        ).all()
        new_match_ids = [match.id for match in sim_matches if match.id not in before_match_ids]
        matches_by_pair = {
            (match.cargo_id, match.vehicle_id): match
            for match in sim_matches
            if match.status in {"recommended", "confirmed"}
        }
        pair_results = []
        for expected in expected_pairs:
            match = matches_by_pair.get((expected["cargo_id"], expected["vehicle_id"]))
            pair_results.append(
                {
                    **expected,
                    "matched": match is not None,
                    "match_id": match.id if match else None,
                    "score": float(match.score) if match else None,
                    "status": match.status if match else None,
                    "quality": ((match.details or {}).get("recommendation_gates") or {}).get("quality") if match else None,
                    "reason": match.reason if match else None,
                }
            )
        false_negatives = [
            item for item in pair_results if item["expected_match"] and not item["matched"]
        ]
        false_positives = [
            item for item in pair_results if not item["expected_match"] and item["matched"]
        ]
        score_values = [
            float(match.score)
            for match in sim_matches
            if match.status in {"recommended", "confirmed"}
        ]
        status_counts = Counter(match.status for match in sim_matches)
        quality_counts = Counter(
            ((match.details or {}).get("recommendation_gates") or {}).get("quality", "missing")
            for match in sim_matches
        )
        classification_counts = Counter(row["classification"] for row in rows)
        side_classification_counts = {
            side: dict(Counter(row["classification"] for row in rows if row["side"] == side))
            for side in ("cargo", "driver")
        }
        missing_entity_rows = [
            row
            for row in rows
            if (row["side"] == "cargo" and row["classification"] == "cargo" and row["entity_id"] is None)
            or (row["side"] == "driver" and row["classification"] == "driver" and row["entity_id"] is None)
            or (row["side"] == "cargo" and row["classification"] != "cargo")
            or (row["side"] == "driver" and row["classification"] != "driver")
        ]
        report = {
            "tag": SIM_TAG,
            "run_id": RUN_ID,
            "seed": seed,
            "requested_messages": count_messages,
            "message_rows": rows,
            "classification_counts": dict(classification_counts),
            "side_classification_counts": side_classification_counts,
            "missing_entity_count": len(missing_entity_rows),
            "missing_entity_rows": missing_entity_rows[:50],
            "cargo_count": len(cargo_ids),
            "vehicle_count": len(vehicle_ids),
            "match_created": match_created,
            "match_updated": match_updated,
            "match_skipped": match_skipped,
            "sim_match_count": len(sim_matches),
            "new_match_count": len(new_match_ids),
            "active_pair_match_count": sum(1 for item in pair_results if item["matched"]),
            "expected_positive_pairs": sum(1 for item in expected_pairs if item["expected_match"]),
            "expected_negative_pairs": sum(1 for item in expected_pairs if not item["expected_match"]),
            "false_negative_count": len(false_negatives),
            "false_positive_count": len(false_positives),
            "status_counts": dict(status_counts),
            "quality_counts": dict(quality_counts),
            "score_summary": {
                "min": min(score_values) if score_values else None,
                "max": max(score_values) if score_values else None,
                "avg": round(sum(score_values) / len(score_values), 2) if score_values else None,
            },
            "pair_results": pair_results,
            "top_matches": [
                {
                    "id": match.id,
                    "cargo_id": match.cargo_id,
                    "vehicle_id": match.vehicle_id,
                    "score": float(match.score),
                    "status": match.status,
                    "quality": ((match.details or {}).get("recommendation_gates") or {}).get("quality"),
                    "reason": match.reason,
                }
                for match in sim_matches[:20]
            ],
            "false_negatives": false_negatives[:20],
            "false_positives": false_positives[:20],
        }
    MatchingService.match_cargo = original_match_cargo  # type: ignore[method-assign]
    MatchingService.match_vehicle = original_match_vehicle  # type: ignore[method-assign]
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(decimal_safe(report), ensure_ascii=False, indent=2), encoding="utf-8")
    LATEST_REPORT_PATH.write_text(json.dumps(decimal_safe(report), ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    report = run()
    print(json.dumps({k: report[k] for k in (
        "tag",
        "requested_messages",
        "cargo_count",
        "vehicle_count",
        "sim_match_count",
        "active_pair_match_count",
        "expected_positive_pairs",
        "expected_negative_pairs",
        "false_negative_count",
        "false_positive_count",
        "classification_counts",
        "side_classification_counts",
        "missing_entity_count",
        "status_counts",
        "quality_counts",
        "score_summary",
    )}, ensure_ascii=False, indent=2))
    print(f"REPORT={REPORT_PATH}")
