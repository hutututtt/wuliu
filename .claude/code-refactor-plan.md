# 代码重构计划：多对多匹配架构

## 阶段1：数据模型调整（1-2天）

### 1.1 创建 Vehicle 表

```python
# app/models/vehicle.py (新文件)

from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from .base import Base

class Vehicle(Base):
    """车辆信息（司机的一个车）"""
    __tablename__ = "vehicles"

    id = Column(Integer, primary_key=True)
    driver_id = Column(Integer, ForeignKey("drivers.id"), nullable=False)
    
    # 车辆基本信息
    license_plate = Column(String(50), nullable=False, unique=True)
    vehicle_type = Column(String(50))  # 货车、大货车、冷柜等
    capacity_tons = Column(Float)
    
    # 实时位置信息
    current_city = Column(String(50))
    current_address = Column(String(255))
    destination_city = Column(String(50))
    destination_address = Column(String(255))
    
    # 状态：available(可接) / busy(运输中) / offline(离线)
    status = Column(String(50), default="available")
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    driver = relationship("Driver", back_populates="vehicles")
    match_records = relationship("MatchRecord", back_populates="vehicle", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Vehicle(id={self.id}, license_plate={self.license_plate}, status={self.status})>"
```

### 1.2 修改 Driver 模型

```python
# app/models/driver.py (修改)

class Driver(Base):
    """司机信息"""
    __tablename__ = "drivers"

    id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    
    # 司机基本信息
    wecom_id = Column(String(100), unique=True)
    name = Column(String(100))
    phone = Column(String(20))
    avatar_url = Column(String(500))
    
    # 信用评分（历史成功率、投诉率等）
    credit_score = Column(Float, default=5.0)
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    customer = relationship("Customer", back_populates="drivers")
    
    # ⭐ 新增：一对多关系
    vehicles = relationship("Vehicle", back_populates="driver", cascade="all, delete-orphan")

    # ❌ 删除以下字段（移到 Vehicle）
    # vehicle_type, capacity_tons, current_city, current_address, etc.

    def __repr__(self):
        return f"<Driver(id={self.id}, name={self.name}, credit_score={self.credit_score})>"
```

### 1.3 修改 MatchRecord 模型

```python
# app/models/match_record.py (修改)

class MatchRecord(Base):
    """多对多匹配记录（货源 ↔ 车辆）"""
    __tablename__ = "match_records"

    id = Column(Integer, primary_key=True)
    cargo_id = Column(Integer, ForeignKey("cargos.id"), nullable=False)
    
    # ⭐ 改为 vehicle_id，而不是 driver_id
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False)
    
    # 推荐信息
    score = Column(Float, default=0.0)  # 综合评分
    distance_km = Column(Float)
    direction_match = Column(Boolean, default=False)  # 方向是否匹配
    vehicle_fit = Column(Boolean, default=False)  # 车型是否合适
    
    # 状态流转
    status = Column(
        String(50),
        default="recommended"
        # recommended(推荐) → notified(已通知) → 
        # confirmed(已确认) → closed_by_admin(后台关闭) / 
        # rejected(拒绝) / completed(完成)
    )
    
    # 时间戳
    recommended_at = Column(DateTime, default=datetime.utcnow)
    notified_at = Column(DateTime)
    confirmed_at = Column(DateTime)
    closed_at = Column(DateTime)
    
    # 后台关闭信息
    closed_by = Column(String(100))  # 关闭人（admin 用户名）
    close_reason = Column(String(255))  # 关闭原因
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    cargo = relationship("Cargo", back_populates="match_records")
    vehicle = relationship("Vehicle", back_populates="match_records")

    def __repr__(self):
        return f"<MatchRecord(id={self.id}, cargo_id={self.cargo_id}, vehicle_id={self.vehicle_id}, status={self.status})>"
```

### 1.4 修改 Cargo 模型

```python
# app/models/cargo.py (修改)

class Cargo(Base):
    """货源信息"""
    __tablename__ = "cargos"

    id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    
    # 货源基本信息
    pickup_city = Column(String(50))
    pickup_address = Column(String(255))
    delivery_city = Column(String(50))
    delivery_address = Column(String(255))
    cargo_name = Column(String(255))
    weight_tons = Column(Float)
    volume = Column(String(100))
    vehicle_type_required = Column(String(50))
    pickup_time = Column(DateTime)
    
    # 状态转换
    status = Column(
        String(50),
        default="collecting"
        # collecting(收集) → pending_match(待匹配) → 
        # partial_matched(部分派单) → fully_matched(全部派单) → 
        # completed(完成) / cancelled(取消)
    )
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    customer = relationship("Customer", back_populates="cargos")
    
    # ⭐ 一对多：一个货源多个匹配记录
    match_records = relationship("MatchRecord", back_populates="cargo", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Cargo(id={self.id}, cargo_name={self.cargo_name}, status={self.status})>"
```

### 1.5 修改 Customer 模型

```python
# app/models/customer.py (修改关系)

class Customer(Base):
    """客户/货主"""
    __tablename__ = "customers"
    
    # ... 其他字段保持不变 ...
    
    # 关系
    messages = relationship("Message", back_populates="customer")
    cargos = relationship("Cargo", back_populates="customer")
    drivers = relationship("Driver", back_populates="customer")  # 一对多
    follow_ups = relationship("FollowUp", back_populates="customer")
    business_sessions = relationship("BusinessSession", back_populates="customer")
```

---

## 阶段2：服务层调整（2-3天）

### 2.1 新增 MatchingService 核心逻辑

```python
# app/services/matching_service.py (重写)

from sqlalchemy.orm import Session
from app.models import Cargo, Vehicle, MatchRecord
from datetime import datetime

class MatchingService:
    """多对多匹配引擎"""
    
    @staticmethod
    def match_all_pending_cargos(db: Session):
        """
        扫描所有待匹配的货源，与所有可用车辆进行匹配
        由 Celery 定时任务调用（每 30 秒）
        """
        pending_cargos = db.query(Cargo).filter(
            Cargo.status.in_(["collecting", "pending_match", "partial_matched"])
        ).all()
        
        for cargo in pending_cargos:
            # 检查货源字段是否完整
            if not MatchingService.is_cargo_complete(cargo):
                continue
            
            # 更新货源状态
            if cargo.status == "collecting":
                cargo.status = "pending_match"
            
            # 获取所有可用车辆
            available_vehicles = db.query(Vehicle).filter(
                Vehicle.status == "available"
            ).all()
            
            # 与每个可用车辆匹配
            for vehicle in available_vehicles:
                if MatchingService.can_match(cargo, vehicle):
                    score = MatchingService.calculate_score(cargo, vehicle)
                    
                    # 检查是否已存在此匹配记录
                    existing = db.query(MatchRecord).filter(
                        MatchRecord.cargo_id == cargo.id,
                        MatchRecord.vehicle_id == vehicle.id,
                        MatchRecord.status.in_(["recommended", "notified"])
                    ).first()
                    
                    if not existing:
                        # 创建新的匹配记录
                        match = MatchRecord(
                            cargo_id=cargo.id,
                            vehicle_id=vehicle.id,
                            score=score,
                            status="recommended"
                        )
                        db.add(match)
        
        db.commit()
    
    @staticmethod
    def can_match(cargo: Cargo, vehicle: Vehicle) -> bool:
        """判断货源和车辆是否可以匹配"""
        # 基本检查
        if cargo.status not in ["collecting", "pending_match", "partial_matched"]:
            return False
        if vehicle.status != "available":
            return False
        
        # 车型检查
        if cargo.vehicle_type_required and vehicle.vehicle_type:
            if cargo.vehicle_type_required != vehicle.vehicle_type:
                return False
        
        # 载重检查
        if cargo.weight_tons and vehicle.capacity_tons:
            if cargo.weight_tons > vehicle.capacity_tons:
                return False
        
        return True
    
    @staticmethod
    def calculate_score(cargo: Cargo, vehicle: Vehicle) -> float:
        """
        计算匹配评分（0-100）
        优先级：距离 > 方向 > 车型 > 信用分
        """
        score = 0.0
        
        # 距离评分（40分）
        if cargo.pickup_city == vehicle.current_city:
            distance_score = 40
        elif cargo.pickup_city.split("-")[0] == vehicle.current_city.split("-")[0]:  # 同省
            distance_score = 20
        else:
            distance_score = 0
        score += distance_score
        
        # 方向评分（30分）
        if cargo.delivery_city == vehicle.destination_city:
            direction_score = 30
        else:
            direction_score = 0
        score += direction_score
        
        # 车型评分（20分）
        if cargo.vehicle_type_required == vehicle.vehicle_type:
            vehicle_fit_score = 20
        else:
            vehicle_fit_score = 0
        score += vehicle_fit_score
        
        # 信用分评分（10分）
        driver = vehicle.driver
        credit_score = min(10, (driver.credit_score / 5.0) * 10)  # 5分制转10分制
        score += credit_score
        
        return min(100, score)
    
    @staticmethod
    def is_cargo_complete(cargo: Cargo) -> bool:
        """检查货源字段是否完整"""
        required_fields = [
            cargo.pickup_city,
            cargo.delivery_city,
            cargo.weight_tons,
            cargo.vehicle_type_required,
            cargo.pickup_time
        ]
        return all(required_fields)
    
    @staticmethod
    def notify_vehicle(db: Session, match: MatchRecord):
        """
        推送通知给司机（由后续消息发送服务调用）
        """
        if match.status != "recommended":
            return
        
        match.status = "notified"
        match.notified_at = datetime.utcnow()
        db.commit()
        
        # TODO: 调用企微消息发送服务
        # send_wecom_message(vehicle.driver.wecom_id, message)
    
    @staticmethod
    def close_cargo_matches(db: Session, cargo_id: int, keep_vehicle_id: int, closed_by: str):
        """
        后台人工关闭货源的其他匹配记录
        保留 keep_vehicle_id 的匹配，关闭其他
        """
        # 关闭所有除了 keep_vehicle_id 之外的匹配
        other_matches = db.query(MatchRecord).filter(
            MatchRecord.cargo_id == cargo_id,
            MatchRecord.vehicle_id != keep_vehicle_id,
            MatchRecord.status.in_(["recommended", "notified", "rejected"])
        ).all()
        
        for match in other_matches:
            match.status = "closed_by_admin"
            match.closed_by = closed_by
            match.close_reason = "其他车辆已确认"
            match.closed_at = datetime.utcnow()
        
        # 更新货源状态
        cargo = db.query(Cargo).get(cargo_id)
        if cargo:
            cargo.status = "fully_matched"
            cargo.updated_at = datetime.utcnow()
        
        db.commit()
```

### 2.2 修改消息分类服务（支持 vehicle 识别）

```python
# app/services/message_classifier.py (修改)

# 在 confirm 分类时，改为查询 MatchRecord(vehicle_id)
# 在 cargo 分类时，改为创建 Cargo（不创建 Driver）
# 在 driver 分类时，改为创建 Driver + Vehicle

# 伪代码示例：
def classify_driver_message(message: Message, db: Session):
    """分类为司机信息"""
    # 提取司机、车牌等信息
    driver_info = extract_driver_info(message.content)
    
    # 查询或创建司机
    driver = db.query(Driver).filter(
        Driver.customer_id == message.customer_id,
        Driver.name == driver_info['name']
    ).first() or Driver(
        customer_id=message.customer_id,
        name=driver_info['name'],
        phone=driver_info.get('phone')
    )
    db.add(driver)
    db.flush()
    
    # 创建车辆
    vehicle = Vehicle(
        driver_id=driver.id,
        license_plate=driver_info['license_plate'],
        vehicle_type=driver_info.get('vehicle_type'),
        capacity_tons=driver_info.get('capacity_tons'),
        status='available'
    )
    db.add(vehicle)
    db.commit()
    
    return vehicle
```

---

## 阶段3：API 层调整（2-3天）

### 3.1 新增热力图 API

```python
# app/api/routes/admin.py (新增)

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Cargo, Vehicle, MatchRecord, Driver
from datetime import datetime

router = APIRouter(prefix="/api/admin/map", tags=["map"])

@router.get("/heatmap")
def get_heatmap(
    city: str = Query(None, description="筛选城市"),
    db: Session = Depends(get_db)
):
    """
    获取热力图数据
    返回：货源、车辆、匹配关系
    """
    query_cargos = db.query(Cargo).filter(
        Cargo.status.in_(["pending_match", "partial_matched"])
    )
    if city:
        query_cargos = query_cargos.filter(Cargo.pickup_city == city)
    
    cargos = query_cargos.all()
    
    query_vehicles = db.query(Vehicle).filter(
        Vehicle.status == "available"
    )
    if city:
        query_vehicles = query_vehicles.filter(Vehicle.current_city == city)
    
    vehicles = query_vehicles.all()
    
    match_records = db.query(MatchRecord).filter(
        MatchRecord.status.in_(["recommended", "notified", "confirmed"])
    ).all()
    
    return {
        "cargos": [
            {
                "id": c.id,
                "city": c.pickup_city,
                "location": [39.904, 116.407],  # TODO: 从地址库获取坐标
                "status": c.status,
                "match_count": len([m for m in match_records if m.cargo_id == c.id]),
                "confirmed_count": len([m for m in match_records if m.cargo_id == c.id and m.status == "confirmed"]),
                "weight": c.weight_tons
            }
            for c in cargos
        ],
        "vehicles": [
            {
                "id": v.id,
                "driver_id": v.driver_id,
                "driver_name": v.driver.name,
                "city": v.current_city,
                "location": [39.905, 116.408],  # TODO: 从地址库获取坐标
                "status": v.status,
                "match_count": len([m for m in match_records if m.vehicle_id == v.id]),
                "confirmed_count": len([m for m in match_records if m.vehicle_id == v.id and m.status == "confirmed"]),
                "vehicle_type": v.vehicle_type
            }
            for v in vehicles
        ],
        "match_records": [
            {
                "id": m.id,
                "cargo_id": m.cargo_id,
                "vehicle_id": m.vehicle_id,
                "status": m.status,
                "score": m.score
            }
            for m in match_records
        ]
    }

@router.get("/matches")
def list_matches(
    cargo_id: int = Query(None),
    vehicle_id: int = Query(None),
    db: Session = Depends(get_db)
):
    """
    查询匹配记录
    支持按货源或车辆筛选
    """
    query = db.query(MatchRecord)
    
    if cargo_id:
        query = query.filter(MatchRecord.cargo_id == cargo_id)
    if vehicle_id:
        query = query.filter(MatchRecord.vehicle_id == vehicle_id)
    
    matches = query.order_by(MatchRecord.score.desc()).all()
    
    return [
        {
            "id": m.id,
            "cargo_id": m.cargo_id,
            "vehicle_id": m.vehicle_id,
            "driver_name": m.vehicle.driver.name,
            "score": m.score,
            "status": m.status,
            "notified_at": m.notified_at,
            "confirmed_at": m.confirmed_at
        }
        for m in matches
    ]

@router.post("/matches/batch-close")
def batch_close_matches(
    cargo_id: int,
    keep_vehicle_id: int,
    closed_by: str = "admin",
    db: Session = Depends(get_db)
):
    """
    批量关闭某个货源的其他匹配（后台人工操作）
    """
    from app.services.matching_service import MatchingService
    
    MatchingService.close_cargo_matches(db, cargo_id, keep_vehicle_id, closed_by)
    
    return {"message": "匹配已关闭"}
```

### 3.2 修改现有 CRUD API

```python
# app/api/routes/admin.py (修改)

# GET /api/admin/drivers/{id}/vehicles
# 新增：查询某个司机的所有车辆

# POST /api/admin/vehicles
# 新增：创建车辆

# PUT /api/admin/vehicles/{id}
# 新增：修改车辆

# DELETE /api/admin/vehicles/{id}
# 新增：删除车辆

# GET /api/admin/cargos/{id}/matches
# 修改：返回该货源的所有匹配记录及其车辆/司机信息
```

---

## 阶段4：Celery 任务调整（1天）

### 4.1 新增匹配任务

```python
# app/jobs/tasks.py (新增/修改)

from celery import shared_task
from app.db import SessionLocal
from app.services.matching_service import MatchingService

@shared_task
def match_pending_cargos():
    """
    定时匹配任务：扫描所有待匹配货源，与可用车辆进行匹配
    Celery Beat 每 30 秒执行一次
    """
    db = SessionLocal()
    try:
        MatchingService.match_all_pending_cargos(db)
    finally:
        db.close()

# celery_app 配置中注册定时任务
# from celery.schedules import schedule
# app.conf.beat_schedule = {
#     'match-pending-cargos': {
#         'task': 'app.jobs.tasks.match_pending_cargos',
#         'schedule': crontab(minute='*/1'),  # 每分钟执行一次
#     },
# }
```

---

## 阶段5：前端调整（2-3天）

### 5.1 热力图组件

```vue
<!-- admin-vue/src/views/MapView.vue (新增/修改) -->

<template>
  <div class="map-view">
    <div class="map-container">
      <div id="map" ref="mapContainer"></div>
    </div>
    <div class="sidebar">
      <div class="filters">
        <input v-model="cityFilter" placeholder="筛选城市" />
      </div>
      <div class="cargo-list">
        <h3>待匹配货源 ({{ cargos.length }})</h3>
        <div v-for="cargo in cargos" :key="cargo.id" class="cargo-item" @click="selectCargo(cargo)">
          <span class="badge">{{ cargo.match_count }} 推荐</span>
          <span>{{ cargo.weight }}吨 - {{ cargo.city }}</span>
        </div>
      </div>
    </div>
    <div class="detail-panel" v-if="selectedCargo">
      <h3>货源详情</h3>
      <p>{{ selectedCargo }}</p>
      <div class="matches">
        <h4>推荐车辆 ({{ selectedCargoMatches.length }})</h4>
        <div v-for="m in selectedCargoMatches" :key="m.id" class="match-item">
          <span :class="'status-' + m.status">{{ m.status }}</span>
          <span>{{ m.driver_name }} - {{ m.score }} 分</span>
          <button v-if="m.status === 'confirmed'" @click="closeOtherMatches(selectedCargo.id, m.vehicle_id)">
            关闭其他匹配
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import * as L from 'leaflet'
import { getHeatmap, listMatches, batchCloseMatches } from '@/api/map'

const mapContainer = ref(null)
const cargos = ref([])
const vehicles = ref([])
const matchRecords = ref([])
const selectedCargo = ref(null)
const selectedCargoMatches = ref([])
const cityFilter = ref('')

let map = null

onMounted(async () => {
  // 初始化地图
  map = L.map(mapContainer.value).setView([39.904, 116.407], 10)
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png').addTo(map)
  
  // 加载热力数据
  loadHeatmap()
})

async function loadHeatmap() {
  const data = await getHeatmap(cityFilter.value)
  cargos.value = data.cargos
  vehicles.value = data.vehicles
  matchRecords.value = data.match_records
  
  // 绘制标记点
  drawMarkers()
}

function drawMarkers() {
  // 绘制货源（红点）
  cargos.value.forEach(cargo => {
    L.circleMarker(cargo.location, {
      radius: 8,
      fillColor: '#ff0000',
      color: '#000',
      weight: 1,
      opacity: 1,
      fillOpacity: 0.8
    }).addTo(map)
  })
  
  // 绘制车辆（绿点）
  vehicles.value.forEach(vehicle => {
    L.circleMarker(vehicle.location, {
      radius: 6,
      fillColor: '#00ff00',
      color: '#000',
      weight: 1,
      opacity: 1,
      fillOpacity: 0.8
    }).addTo(map)
  })
}

async function selectCargo(cargo) {
  selectedCargo.value = cargo
  const matches = await listMatches(cargo.id, null)
  selectedCargoMatches.value = matches
}

async function closeOtherMatches(cargoId, keepVehicleId) {
  await batchCloseMatches(cargoId, keepVehicleId)
  loadHeatmap()
}
</script>
```

---

## 阶段6：数据库迁移脚本

```sql
-- migration: add_vehicle_table.sql

-- 1. 创建 vehicles 表
CREATE TABLE vehicles (
    id INT PRIMARY KEY AUTO_INCREMENT,
    driver_id INT NOT NULL,
    license_plate VARCHAR(50) NOT NULL UNIQUE,
    vehicle_type VARCHAR(50),
    capacity_tons FLOAT,
    current_city VARCHAR(50),
    current_address VARCHAR(255),
    destination_city VARCHAR(50),
    destination_address VARCHAR(255),
    status VARCHAR(50) DEFAULT 'available',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (driver_id) REFERENCES drivers(id),
    INDEX idx_driver_status (driver_id, status)
);

-- 2. 从 drivers 表迁移数据到 vehicles
INSERT INTO vehicles (driver_id, license_plate, vehicle_type, capacity_tons, current_city, destination_city, status)
SELECT id, vehicle_plate, vehicle_type, capacity_tons, current_city, destination_city, status
FROM drivers
WHERE vehicle_plate IS NOT NULL;

-- 3. drivers 表删除车辆字段
ALTER TABLE drivers 
    DROP COLUMN vehicle_type,
    DROP COLUMN capacity_tons,
    DROP COLUMN current_city,
    DROP COLUMN destination_city,
    DROP COLUMN vehicle_plate;

-- 4. 修改 match_records 表
ALTER TABLE match_records 
    CHANGE COLUMN driver_id vehicle_id INT NOT NULL,
    ADD COLUMN status VARCHAR(50) DEFAULT 'recommended',
    ADD COLUMN closed_by VARCHAR(100),
    ADD COLUMN close_reason VARCHAR(255),
    ADD COLUMN confirmed_at TIMESTAMP,
    ADD COLUMN closed_at TIMESTAMP,
    ADD FOREIGN KEY (vehicle_id) REFERENCES vehicles(id),
    DROP FOREIGN KEY match_records_ibfk_2;

-- 5. 优化索引
CREATE INDEX idx_match_cargo_status ON match_records(cargo_id, status);
CREATE INDEX idx_match_vehicle_status ON match_records(vehicle_id, status);
```

---

## 验收标准

- [ ] Vehicle 表创建并从 Driver 迁移数据
- [ ] MatchRecord 从 driver_id 改为 vehicle_id
- [ ] MatchingService 实现多对多匹配逻辑
- [ ] 热力图 API 返回正确数据
- [ ] 后台人工关闭匹配功能正常
- [ ] Celery 定时任务每 30 秒执行一次
- [ ] 前端热力图能正确渲染标记点
- [ ] 测试：一个货源推荐给多个司机，司机确认后关闭其他匹配
