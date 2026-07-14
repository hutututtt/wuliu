from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Cargo, Customer, Driver, FollowUp, MatchRecord, Vehicle
from app.services.matching_service import (
    MatchingService,
    close_match_notice_follow_ups,
    ensure_match_confirmed_follow_ups,
    mark_match_superseded,
)

router = APIRouter(tags=["heatmap"])


@router.get("/data")
def get_heatmap_data(
    city: str | None = Query(None),
    status: str | None = Query(None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    获取热力图数据：待匹配货源、可用车辆、活跃匹配
    返回 GeoJSON 格式 + 统计数据
    """
    cargos = db.scalars(
        select(Cargo).where(
            Cargo.status.in_(["pending_match", "collecting"])
            if not status
            else Cargo.status == status
        )
    ).all()

    vehicles = db.scalars(
        select(Vehicle).where(Vehicle.status == "available")
    ).all()

    cargo_features = []
    for cargo in cargos:
        if city and cargo.from_city != city:
            continue
        feature = {
            "type": "Feature",
            "id": f"cargo_{cargo.id}",
            "properties": {
                "type": "cargo",
                "cargo_id": cargo.id,
                "customer_id": cargo.customer_id,
                "goods_name": cargo.goods_name,
                "from_city": cargo.from_city,
                "to_city": cargo.to_city,
                "weight_ton": float(cargo.weight_ton) if cargo.weight_ton else None,
                "truck_type": cargo.truck_type_required,
                "status": cargo.status,
            },
            "geometry": {
                "type": "Point",
                "coordinates": [0, 0],  # 实际应从地理编码获取
            },
        }
        cargo_features.append(feature)

    vehicle_features = []
    for vehicle in vehicles:
        if city and vehicle.current_city != city:
            continue
        driver = vehicle.driver
        customer = driver.customer if driver else None
        feature = {
            "type": "Feature",
            "id": f"vehicle_{vehicle.id}",
            "properties": {
                "type": "vehicle",
                "vehicle_id": vehicle.id,
                "driver_id": vehicle.driver_id,
                "customer_id": driver.customer_id if driver else None,
                "driver_name": driver.driver_name if driver else None,
                "plate_number": vehicle.plate_number,
                "truck_type": vehicle.truck_type,
                "capacity_ton": float(vehicle.capacity_ton) if vehicle.capacity_ton else None,
                "current_city": vehicle.current_city,
                "target_city": vehicle.target_city,
                "status": vehicle.status,
            },
            "geometry": {
                "type": "Point",
                "coordinates": [0, 0],
            },
        }
        vehicle_features.append(feature)

    from sqlalchemy import func

    match_count = db.scalar(
        select(func.count(MatchRecord.id)).where(
            MatchRecord.status == "recommended"
        )
    ) or 0

    # 构建货源和车辆列表供前端直接使用
    cargo_list = []
    for cargo in cargos:
        cargo_list.append({
            "id": cargo.id,
            "customer_id": cargo.customer_id,
            "goods_name": cargo.goods_name,
            "from_city": cargo.from_city,
            "from_address": cargo.from_address,
            "to_city": cargo.to_city,
            "to_address": cargo.to_address,
            "weight_ton": float(cargo.weight_ton) if cargo.weight_ton else None,
            "truck_type": cargo.truck_type_required,
            "status": cargo.status,
        })

    vehicle_list = []
    for vehicle in vehicles:
        driver = vehicle.driver
        vehicle_list.append({
            "id": vehicle.id,
            "driver_id": vehicle.driver_id,
            "driver_name": driver.driver_name if driver else None,
            "plate_number": vehicle.plate_number,
            "truck_type": vehicle.truck_type,
            "capacity_ton": float(vehicle.capacity_ton) if vehicle.capacity_ton else None,
            "current_city": vehicle.current_city,
            "target_city": vehicle.target_city,
            "status": vehicle.status,
        })

    return {
        "type": "FeatureCollection",
        "features": cargo_features + vehicle_features,
        "cargos": cargo_list,
        "vehicles": vehicle_list,
        "statistics": {
            "pending_cargo_count": len(cargo_features),
            "available_vehicle_count": len(vehicle_features),
            "active_match_count": match_count,
        },
    }


@router.get("/cargo/{cargo_id}/matches")
def get_cargo_matches(
    cargo_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """获取某货源的所有推荐车辆"""
    cargo = db.get(Cargo, cargo_id)
    if not cargo:
        return {"error": "Cargo not found"}

    matches = db.scalars(
        select(MatchRecord)
        .where(MatchRecord.cargo_id == cargo_id)
        .order_by(MatchRecord.score.desc())
    ).all()

    match_list = []
    for match in matches:
        vehicle = db.get(Vehicle, match.vehicle_id)
        driver = vehicle.driver if vehicle else None
        customer = driver.customer if driver else None

        match_list.append({
            "match_id": match.id,
            "vehicle_id": match.vehicle_id,
            "driver_id": driver.id if driver else None,
            "customer_id": customer.id if customer else None,
            "driver_name": driver.driver_name if driver else None,
            "phone": driver.phone if driver else None,
            "plate_number": vehicle.plate_number if vehicle else None,
            "truck_type": vehicle.truck_type if vehicle else None,
            "score": float(match.score) if match.score else 0,
            "status": match.status,
            "reason": match.reason,
        })

    return {
        "cargo_id": cargo_id,
        "cargo": {
            "goods_name": cargo.goods_name,
            "from_city": cargo.from_city,
            "to_city": cargo.to_city,
            "weight_ton": float(cargo.weight_ton) if cargo.weight_ton else None,
            "status": cargo.status,
        },
        "matches": match_list,
    }


@router.post("/cargo/{cargo_id}/confirm-match")
def confirm_match(
    cargo_id: int,
    vehicle_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """确认货源与车辆的匹配，关闭其他匹配"""
    cargo = db.get(Cargo, cargo_id)
    vehicle = db.get(Vehicle, vehicle_id)
    match = db.scalar(
        select(MatchRecord).where(
            MatchRecord.cargo_id == cargo_id,
            MatchRecord.vehicle_id == vehicle_id,
        )
    )

    if not cargo or not vehicle or not match:
        return {"error": "Cargo, Vehicle, or Match not found"}

    if match.status not in {"recommended", "confirmed"}:
        return {
            "error": f"Match status cannot change from {match.status} to confirmed",
            "match_id": match.id,
            "status": match.status,
        }
    if match.status == "confirmed":
        close_match_notice_follow_ups(db, match.id)
        ensure_match_confirmed_follow_ups(db, match, cargo, vehicle)
        closed_count = MatchingService(db).close_duplicate_confirmed_matches(
            cargo_id=cargo_id,
            vehicle_id=vehicle_id,
            preferred_match=match,
        )
        db.commit()
        return {
            "status": "success",
            "cargo_id": cargo_id,
            "vehicle_id": vehicle_id,
            "match_id": match.id,
            "closed_count": closed_count,
        }

    match.status = "confirmed"
    cargo.status = "matched"
    vehicle.status = "on_trip"
    close_match_notice_follow_ups(db, match.id)
    ensure_match_confirmed_follow_ups(db, match, cargo, vehicle)
    duplicate_closed_count = MatchingService(db).close_duplicate_confirmed_matches(
        cargo_id=cargo_id,
        vehicle_id=vehicle_id,
        preferred_match=match,
    )

    other_matches = db.scalars(
        select(MatchRecord).where(
            MatchRecord.id != match.id,
            MatchRecord.status == "recommended",
            (MatchRecord.cargo_id == cargo_id) | (MatchRecord.vehicle_id == vehicle_id),
            MatchRecord.status != "confirmed",
        )
    ).all()

    for other_match in other_matches:
        close_reason = "其他司机已确认" if other_match.cargo_id == cargo_id else "车辆已确认其他货源"
        mark_match_superseded(other_match, close_reason, closed_by="admin")

    db.commit()

    return {
        "status": "success",
        "cargo_id": cargo_id,
        "vehicle_id": vehicle_id,
        "match_id": match.id,
        "closed_count": len(other_matches) + duplicate_closed_count,
    }


@router.post("/cargo/{cargo_id}/reject-all")
def reject_all_matches(
    cargo_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """关闭当前活跃推荐匹配，货源重新进入待匹配状态"""
    cargo = db.get(Cargo, cargo_id)
    if not cargo:
        return {"error": "Cargo not found"}

    matches = db.scalars(
        select(MatchRecord).where(
            MatchRecord.cargo_id == cargo_id,
            MatchRecord.status == "recommended",
        )
    ).all()

    closed_count = 0
    for match in matches:
        mark_match_superseded(match, "货主拒绝", closed_by="admin")
        closed_count += 1

    has_settled_match = bool(
        db.scalar(
            select(MatchRecord.id)
            .where(
                MatchRecord.cargo_id == cargo_id,
                MatchRecord.status.in_(["confirmed", "completed"]),
            )
            .limit(1)
        )
    )
    if not has_settled_match:
        cargo.status = "pending_match"
    db.commit()

    return {
        "status": "success",
        "cargo_id": cargo_id,
        "closed_count": closed_count,
        "cargo_status": cargo.status,
    }


@router.get("/statistics")
def get_statistics(
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """获取热力图统计数据"""
    from sqlalchemy import func

    pending_cargo_count = db.scalar(
        select(func.count(Cargo.id)).where(Cargo.status == "pending_match")
    ) or 0
    available_vehicle_count = db.scalar(
        select(func.count(Vehicle.id)).where(Vehicle.status == "available")
    ) or 0
    recommended_match_count = db.scalar(
        select(func.count(MatchRecord.id)).where(MatchRecord.status == "recommended")
    ) or 0
    confirmed_match_count = db.scalar(
        select(func.count(MatchRecord.id)).where(MatchRecord.status == "confirmed")
    ) or 0

    return {
        "pending_cargo_count": pending_cargo_count,
        "available_vehicle_count": available_vehicle_count,
        "recommended_match_count": recommended_match_count,
        "confirmed_match_count": confirmed_match_count,
        "timestamp": datetime.now(UTC).isoformat(),
    }
