# 产品重新设计：多对多动态匹配 + 人工关闭

## 核心交易流程

```
货源 (Cargo) ──┐
              ├─→ 匹配引擎 ──→ MatchRecord (推荐)
司机-车辆 (Driver-Vehicle) ──┘
                    │
                    ├─→ 热力图展示 (可视化)
                    │
                    └─→ 通知推送给司机
                         ├─ 司机确认接单
                         └─ 后台人工关闭匹配
                              (更新 MatchRecord.status = confirmed/closed)
```

## 数据模型重塑

### 1. 司机-车辆关系（一对多）

```python
# 旧模型问题：Driver 里混了车辆信息，一个司机多个车无法表示

class Driver(Base):
    """司机基本信息"""
    __tablename__ = "drivers"
    
    id: int
    customer_id: int  # 关联发货客户
    name: str
    phone: str
    status: str  # available / offline
    credit_score: float  # 历史成功率、信誉
    
    vehicles: List["Vehicle"]  # 关系：一个司机多个车

class Vehicle(Base):
    """车辆信息"""
    __tablename__ = "vehicles"
    
    id: int
    driver_id: int
    license_plate: str
    vehicle_type: str  # 货车、大货车、冷柜等
    capacity_tons: float
    current_city: str
    current_address: str
    destination_city: str
    destination_address: str
    status: str  # available(可接) / busy(运输中) / offline(离线)
    
    match_records: List["MatchRecord"]  # 关系：一个车辆多个匹配

# 迁移策略：
# - Driver.vehicle_type → Vehicle.vehicle_type
# - Driver 新增 vehicles 关系
# - 查询时改成 filter(Vehicle.status == 'available')
```

### 2. 货源-匹配记录（一对多）

```python
class Cargo(Base):
    """货源信息"""
    __tablename__ = "cargos"
    
    id: int
    customer_id: int
    pickup_city: str
    pickup_address: str
    delivery_city: str
    delivery_address: str
    cargo_name: str
    weight_tons: float
    volume: str
    vehicle_type_required: str
    pickup_time: datetime
    status: str
    # collecting(收集) → pending_match(待匹配) → 
    # partial_matched(部分派单) → fully_matched(全部派单) → 
    # completed(完成) / cancelled(取消)
    
    match_records: List["MatchRecord"]  # 关系：一个货源多个匹配

class MatchRecord(Base):
    """多对多匹配记录"""
    __tablename__ = "match_records"
    
    id: int
    cargo_id: int
    vehicle_id: int  # 改为 vehicle_id，而不是 driver_id
    
    # 推荐信息
    score: float  # 综合评分
    distance_km: float
    direction_match: bool  # 方向是否吻合
    vehicle_fit: bool  # 车型是否合适
    
    # 状态流转
    status: str
    # recommended(推荐中) → notified(已通知) → 
    # confirmed(司机确认) → closed_by_admin(后台关闭) → 
    # rejected(司机拒绝) / superseded(被取代)
    
    recommended_at: datetime
    notified_at: datetime
    confirmed_at: datetime
    closed_at: datetime
    closed_by: str  # 关闭人（admin 用户名）
    close_reason: str  # 关闭原因：已装货、其他货源更优、司机取消等
    
    created_at: datetime
    updated_at: datetime
```

### 3. 货源状态流转的细节

```
一个货源可能被多个司机匹配的生命周期：

┌─ Cargo 入库 (status=collecting)
│  ├─ 缺字段 → 追问 → 字段补齐
│  └─ 转为 status=pending_match
│
├─ 匹配引擎扫描
│  └─ 创建 N 个 MatchRecord (status=recommended)
│     ├─ MatchRecord#1 (Driver-Vehicle#1) → 推送通知
│     ├─ MatchRecord#2 (Driver-Vehicle#2) → 推送通知
│     └─ MatchRecord#N (Driver-Vehicle#N) → 推送通知
│
├─ 司机响应
│  ├─ Driver#1 确认 → MatchRecord#1.status=confirmed
│  ├─ Driver#2 拒绝 → MatchRecord#2.status=rejected
│  └─ Driver#3 未回应 → 等待或过期
│
├─ 后台人工关闭
│  ├─ 看到 MatchRecord#1 已确认
│  ├─ 点击"关闭此货源的其他匹配"
│  └─ MatchRecord#2、#N 都变为 status=closed_by_admin
│
└─ Cargo 状态变为 fully_matched，后续关闭
   (或如果只部分派单，可改为 partial_matched 继续匹配其他货)
```

## 业务流程梳理

### 流程1：消息入库 → 创建货源/司机

```
客户发消息："北京到杭州，3吨，明天装货"
  → MessageIngestService 入库
  → MessageClassifier 分类为 "cargo"
  → 提取结构化字段：pickup_city=北京, delivery_city=杭州, weight=3
  → 检查缺字段 → 追问地址、车型等
  → 补齐后创建 Cargo(status=collecting → pending_match)

客户发消息："我有个司机叫小王，车牌鲁Q12345"
  → MessageClassifier 分类为 "driver"
  → 提取：driver_name=小王, license_plate=鲁Q12345
  → 创建 Vehicle(driver_id=..., license_plate=..., status=available)
```

### 流程2：多对多匹配 + 通知推送

```
Celery 定时任务（每 30 秒）：
  for cargo in pending_match_cargos:
    for vehicle in available_vehicles:
      if can_match(cargo, vehicle):
        score = calculate_score(cargo, vehicle)
        match = MatchRecord(
          cargo_id=cargo.id,
          vehicle_id=vehicle.id,
          score=score,
          status='recommended'
        )
        db.add(match)
    db.commit()

消息推送（Celery 任务）：
  for match in MatchRecord.filter(status='recommended'):
    msg = f"货源：{cargo.cargo_name}, {cargo.weight}吨"
           f"从{cargo.pickup_city}到{cargo.delivery_city}"
           f"预计收益：¥ {estimate_fee(cargo, vehicle)}"
    send_wecom_msg(vehicle.driver.wecom_id, msg)
    match.status = 'notified'
    match.notified_at = now()
```

### 流程3：司机确认 → 后台关闭

```
司机在企微回复："可以接，明天出发"
  → MessageClassifier 分类为 "confirm"
  → 找到对应的 MatchRecord(cargo_id=X, vehicle_id=Y)
  → 更新 MatchRecord.status = 'confirmed'
  → 更新 Vehicle.status = 'busy'
  → 后台热力图显示：这个货源已有确认司机

后台运营查看热力图：
  ├─ 看到货源 ID#123 有多个匹配记录
  ├─ 其中 MatchRecord#1 (司机小王) 已 confirmed
  ├─ MatchRecord#2、#3 还在 recommended/notified
  └─ 点击"关闭此货源的其他匹配"
     → 批量更新：MatchRecord#2、#3 变为 closed_by_admin
     → 这样其他司机就不会再被推送此货源了

最终状态：
  Cargo#123.status = fully_matched (或 partial_matched)
  MatchRecord#1: confirmed (小王已接单)
  MatchRecord#2: closed_by_admin (其他司机取消)
  MatchRecord#3: closed_by_admin (其他司机取消)
```

## 热力图需求调整

### 热力图显示的数据

```javascript
// GET /api/admin/map/heatmap
{
  "cargos": [
    {
      "id": 123,
      "city": "北京",
      "location": [39.904, 116.407],
      "status": "pending_match",
      "match_count": 3,  // 已推送给 3 个司机
      "confirmed_count": 0,  // 还没司机确认
      "weight": 3
    }
  ],
  "vehicles": [
    {
      "id": 456,
      "driver_id": 789,
      "driver_name": "小王",
      "city": "北京",
      "location": [39.905, 116.408],
      "status": "available",  // 可接单
      "match_count": 2,  // 收到 2 个货源推荐
      "confirmed_count": 0,  // 还没确认
      "vehicle_type": "货车"
    }
  ],
  "match_records": [
    {
      "id": 1001,
      "cargo_id": 123,
      "vehicle_id": 456,
      "status": "notified",
      "score": 95
    }
  ]
}
```

### 热力图交互

```
运营后台：
  ├─ 看到北京地区货源密度 (热度红点)
  ├─ 看到附近可用司机 (绿点)
  ├─ 鼠标悬停货源点 → 弹出：
  │   ├─ 货源详情：3 吨，北京→杭州
  │   ├─ 已推送司机：小王、老李、小张 (3 人)
  │   ├─ 已确认司机：无
  │   └─ 按钮：[查看所有匹配] [手动关闭匹配] [重新派单]
  │
  ├─ 点击 [查看所有匹配]
  │   └─ 弹出表格显示 3 个 MatchRecord：
  │       ├─ 小王：score=95, status=notified (待回应)
  │       ├─ 老李：score=88, status=rejected (拒绝)
  │       └─ 小张：score=82, status=confirmed (已确认) ✓
  │
  ├─ 点击 [手动关闭匹配]
  │   └─ 批量关闭小王、老李的匹配记录
  │       (因为小张已确认，其他人不需要了)
  │
  └─ 货源状态变为 "已派单"，从待匹配列表移出
```

## 后台 API 端点新增/改动

```python
# GET /api/admin/map/heatmap
# 返回实时热力数据（货源、司机、匹配关系）

# GET /api/admin/matches?cargo_id=123
# 查看某个货源的所有匹配记录

# GET /api/admin/matches?vehicle_id=456
# 查看某个车辆收到的所有货源推荐

# POST /api/admin/matches/{match_id}/confirm
# 人工确认一个匹配（如果司机没及时回复）

# POST /api/admin/matches/batch-close
# 批量关闭某个货源的其他匹配
# payload: { cargo_id: 123, keep_match_id: 1001 }

# PUT /api/admin/cargos/{id}/status
# 更新货源状态（pending_match → fully_matched）

# POST /api/admin/vehicles/{id}/reassign
# 车辆重新分配（司机有多个车时）
```

## 数据库迁移计划

```sql
-- 1. 创建 Vehicle 表
CREATE TABLE vehicles (
    id INT PRIMARY KEY AUTO_INCREMENT,
    driver_id INT NOT NULL,
    license_plate VARCHAR(50),
    vehicle_type VARCHAR(50),
    capacity_tons FLOAT,
    current_city VARCHAR(50),
    current_address VARCHAR(255),
    destination_city VARCHAR(50),
    destination_address VARCHAR(255),
    status VARCHAR(50) DEFAULT 'available',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (driver_id) REFERENCES drivers(id)
);

-- 2. Driver 表移除车辆字段，保留司机信息
ALTER TABLE drivers 
  DROP COLUMN vehicle_type,
  DROP COLUMN capacity_tons,
  DROP COLUMN current_city,
  DROP COLUMN destination_city;

-- 3. MatchRecord 改为 vehicle_id 而不是 driver_id
ALTER TABLE match_records 
  DROP COLUMN driver_id,
  ADD COLUMN vehicle_id INT NOT NULL,
  ADD COLUMN status VARCHAR(50) DEFAULT 'recommended',
  ADD COLUMN closed_by VARCHAR(100),
  ADD COLUMN close_reason VARCHAR(255),
  ADD COLUMN confirmed_at TIMESTAMP,
  ADD COLUMN closed_at TIMESTAMP,
  ADD FOREIGN KEY (vehicle_id) REFERENCES vehicles(id);

-- 4. 优化索引
CREATE INDEX idx_vehicle_status ON vehicles(status);
CREATE INDEX idx_match_cargo_status ON match_records(cargo_id, status);
CREATE INDEX idx_match_vehicle_status ON match_records(vehicle_id, status);
```

## 流程示例：完整场景

```
时间线：

T0:
  货主发消息："北京建国门到杭州，3 吨，明早 8 点"
  → 创建 Cargo#123(status=collecting)

T5min:
  后台确认信息补齐
  → Cargo#123.status = pending_match

T6min:
  Celery 定时任务扫描
  → 找到 3 个可用车辆：小王(北京)、老李(北京)、小张(河北)
  → 创建 3 个 MatchRecord(status=recommended)
  → 推送通知给 3 个司机

T7min:
  小王在企微回复："可以，8 点到建国门接货"
  → MessageClassifier 识别为 confirm
  → MatchRecord#1(小王).status = confirmed
  → Vehicle(小王).status = busy

T8min:
  后台热力图显示：
    货源#123: 3 个推荐，1 个已确认
    ├─ 小王：✓ confirmed
    ├─ 老李：waiting
    └─ 小张：waiting
  
  运营看到小王已确认，点击"关闭此货源的其他匹配"
  → MatchRecord#2(老李).status = closed_by_admin
  → MatchRecord#3(小张).status = closed_by_admin
  → Cargo#123.status = fully_matched

T20min:
  小王装货完成，发消息："已装，出发去杭州"
  → MessageClassifier 识别为 complete
  → Cargo#123.status = completed
  → MatchRecord#1.status = completed
  → Vehicle(小王).status = available（恢复可用）
```

## 关键业务规则

| 规则 | 说明 |
|------|------|
| 一个货源多个司机 | MatchRecord 的 cargo_id 可重复 |
| 一个司机多个车 | Vehicle 表，每个车一条记录 |
| 一个司机一个客户 | Driver.customer_id，司机只属于一个货主 |
| 一个客户多个货源 | Cargo 表，customer_id 可重复 |
| 匹配的生命周期 | recommended → notified → (confirmed \| rejected) → closed_by_admin \| completed |
| 车辆状态转换 | available ↔ busy ↔ offline |
| 货源状态转换 | collecting → pending_match → (fully_matched \| partial_matched) → completed \| cancelled |

