# 基于真实代码的重构方案

## 核心变化（vs 现有架构）

### 1. 数据模型调整

#### ❌ 现在
```python
Driver:
  customer_id
  current_city / current_address      # 车的属性！
  target_city / target_address
  truck_type / truck_length / capacity_ton
  available_time

MatchRecord:
  driver_id  # 一对一
  status: recommended/quoted/confirmed
```

#### ✅ 改为
```python
Driver:
  customer_id
  # 只保留司机属性
  phone / plate_number / wecom_id
  credit_level
  
  # 新增关系
  vehicles: List[Vehicle]

Vehicle:  # 新增模型
  driver_id
  current_city / current_address       # 车的位置
  target_city / target_address
  truck_type / truck_length / capacity_ton
  status: available/on_trip/offline
  available_time
  plate_number  # 车牌归属于车

MatchRecord:
  vehicle_id  # 改为 vehicle_id（多对多枢纽）
  cargo_id
  status: recommended/notified/confirmed/closed_by_admin/rejected/completed
  closed_by / close_reason  # 后台关闭记录
  score / details / reason
```

---

### 2. 消息分类流程调整

#### 现在的问题
```
Message 进来
  → ContextualUnderstandingService.understand()
    ├─ AILearningService.match()  (查学习缓存)
    ├─ MessageClassifier.classify()  (规则分类)
    ├─ AI 增强
    └─ 返回 ClassificationResult
  
  → MessageIngestService.ingest_message()
    ├─ 存储 Message 记录
    ├─ BusinessSessionService.apply_classification()
    │   ├─ _apply_cargo()
    │   │   └─ 直接创建 Cargo (status=collecting)
    │   │   └─ 立即触发 MatchingService.match_cargo()
    │   │
    │   └─ _apply_driver()
    │       └─ 直接创建 Driver (假设车完整)
    │       └─ 立即触发 MatchingService.match_driver()
    │
    ├─ AutoReplyService
    │   └─ 检查是否需要自动追问
    │   └─ 发送追问文案
    │
    └─ 记录 follow_up (session_missing/session_ready)

问题：
1. 字段不完整也直接创建 Cargo/Driver
2. 匹配逻辑和追问逻辑混在一起
3. 无法对应多对多（Vehicle 还不存在）
```

#### ✅ 改为（新流程）

```python
Message 进来
  → ContextualUnderstandingService.understand()
    ├─ 分类 (规则→学习→AI)
    └─ 返回 {category, parsed_result, ...}

  → MessageIngestService.ingest_message()
    ├─ 存储 Message 记录
    ├─ 调用 FieldExtractorService.extract_fields()  # 新增
    │   ├─ 从 parsed_result 和上下文提取字段
    │   ├─ 检查字段完整性
    │   └─ 返回 {extracted_fields, missing_fields}
    │
    ├─ 判断字段是否完整？
    │   │
    │   ├─ NO (缺字段)
    │   │   └─ 创建 follow_up (session_missing)
    │   │   └─ AutoReplyService 发送追问
    │   │   └─ 不创建 Cargo/Driver/Vehicle
    │   │
    │   └─ YES (字段完整)
    │       └─ BusinessSessionService.apply_classification()
    │           ├─ _apply_cargo()
    │           │   ├─ 创建 Cargo (status=pending_match)
    │           │   └─ 触发 MatchingService.match_cargo()
    │           │       └─ 为 Cargo 找所有合适的 Vehicle
    │           │       └─ 创建 N 个 MatchRecord (status=recommended)
    │           │
    │           ├─ _apply_driver()
    │           │   ├─ 创建/查询 Driver
    │           │   ├─ 创建 Vehicle (status=available)
    │           │   └─ 触发 MatchingService.match_driver()
    │           │       └─ 为 Vehicle 找所有待匹配 Cargo
    │           │       └─ 创建 N 个 MatchRecord (status=recommended)
    │           │
    │           └─ 创建 follow_up (session_ready)
    │
    └─ 记录学习候选项
```

---

### 3. 字段提取服务（新增）

```python
# app/services/field_extractor_service.py (新文件)

class FieldExtractorService:
    """从分类结果中提取和验证字段"""
    
    # 货源必填字段
    CARGO_REQUIRED_FIELDS = [
        "from_city", "from_address",
        "to_city", "to_address",
        "goods_name", "weight_ton", "truck_type"
    ]
    
    # 车源必填字段
    VEHICLE_REQUIRED_FIELDS = [
        "from_city", "to_city",
        "truck_type", "capacity_ton",
        "plate_number"
    ]
    
    @staticmethod
    def extract_and_validate_cargo(
        parsed_result: dict,
        conversation_history: List[dict] = None,
        session_state: dict = None
    ) -> tuple[dict, List[str]]:
        """
        提取并验证货源字段
        
        返回：(extracted_fields, missing_fields)
        """
        extracted = {}
        
        # 1. 从 parsed_result 提取
        for field in FieldExtractorService.CARGO_REQUIRED_FIELDS:
            value = parsed_result.get(field)
            if value:
                extracted[field] = value
        
        # 2. 从 session_state 补充（复用之前的信息）
        if session_state:
            for field in ["from_city", "to_city", "goods_name"]:
                if field not in extracted and field in session_state:
                    extracted[field] = session_state[field]
        
        # 3. 从对话历史补充（\"上次的线路\")
        if conversation_history:
            for msg in conversation_history[-5:]:  # 最近5条
                for field in FieldExtractorService.CARGO_REQUIRED_FIELDS:
                    if field not in extracted and field in msg.get("parsed_result", {}):
                        extracted[field] = msg["parsed_result"][field]
                        break
        
        # 4. 检查缺失
        missing = [
            f for f in FieldExtractorService.CARGO_REQUIRED_FIELDS
            if f not in extracted or not extracted[f]
        ]
        
        return extracted, missing
    
    @staticmethod
    def extract_and_validate_vehicle(
        parsed_result: dict,
        conversation_history: List[dict] = None,
        session_state: dict = None
    ) -> tuple[dict, List[str]]:
        """
        提取并验证车源字段
        
        返回：(extracted_fields, missing_fields)
        """
        extracted = {}
        
        for field in FieldExtractorService.VEHICLE_REQUIRED_FIELDS:
            value = parsed_result.get(field)
            if value:
                extracted[field] = value
        
        # 类似货源逻辑
        if session_state:
            for field in ["from_city", "to_city"]:
                if field not in extracted and field in session_state:
                    extracted[field] = session_state[field]
        
        missing = [
            f for f in FieldExtractorService.VEHICLE_REQUIRED_FIELDS
            if f not in extracted or not extracted[f]
        ]
        
        return extracted, missing
    
    @staticmethod
    def generate_ask_message(missing_fields: List[str], cargo_or_driver: str = "cargo") -> str:
        """生成自动追问文案"""
        field_names = {
            # 货源
            "from_city": "装货地的城市",
            "from_address": "装货地的具体位置",
            "to_city": "卸货地的城市",
            "to_address": "卸货地的具体位置",
            "goods_name": "货物名称是什么",
            "weight_ton": "货的重量(吨)",
            "truck_type": "需要什么车型",
            
            # 车源
            "plate_number": "车牌号",
            "capacity_ton": "车的载重(吨)",
        }
        
        fields_text = "、".join(
            field_names.get(f, f) for f in missing_fields[:3]  # 最多问3个
        )
        
        if cargo_or_driver == "cargo":
            return f"亲，为了给您找到最合适的司机，还需要确认一下{fields_text}呢❤️"
        else:
            return f"亲，为了给您安排最适合的货源，还需要确认一下{fields_text}呢❤️"
```

---

### 4. 消息入库服务调整

```python
# app/services/message_ingest.py (修改)

class MessageIngestService:
    
    @staticmethod
    async def ingest_message(
        payload: dict,
        customer_id: int,
        classification: ClassificationResult,
        db: Session
    ):
        """
        改进的消息入库流程
        """
        
        # 1. 存储 Message 记录（同现在）
        message = Message(
            customer_id=customer_id,
            source=payload.get("source"),
            classification=classification.category,
            parsed_result=classification.parsed_result,
            parsing_meta={"parse_source": classification.parse_source},
            content=payload.get("text")
        )
        db.add(message)
        db.flush()
        
        # 2. 根据分类类型处理
        if classification.category == "cargo":
            await MessageIngestService._handle_cargo_message(
                message, classification, customer_id, db
            )
        elif classification.category == "driver":
            await MessageIngestService._handle_driver_message(
                message, classification, customer_id, db
            )
        elif classification.category in ["confirm", "reject", "complete", "cancel"]:
            await MessageIngestService._handle_action_message(
                message, classification, customer_id, db
            )
        else:
            # chat / ignore
            pass
        
        db.commit()
    
    @staticmethod
    async def _handle_cargo_message(
        message: Message,
        classification: ClassificationResult,
        customer_id: int,
        db: Session
    ):
        """处理货源消息"""
        
        # 提取并验证字段
        extracted, missing = FieldExtractorService.extract_and_validate_cargo(
            parsed_result=classification.parsed_result,
            conversation_history=None,  # TODO: 从 BusinessSession 获取历史
            session_state=None
        )
        
        if missing:
            # ❌ 字段不完整 → 追问，不创建对象
            follow_up = FollowUp(
                customer_id=customer_id,
                follow_type="session_missing",
                title=f"货源信息不完整 (缺: {', '.join(missing)})",
                content=FieldExtractorService.generate_ask_message(missing, "cargo"),
                marker=f"cargo:missing:{','.join(missing)}",
                status="open"
            )
            db.add(follow_up)
            
            # 发送自动追问
            await AutoReplyService.send_follow_up_message(customer_id, follow_up, db)
            return
        
        # ✅ 字段完整 → 创建 Cargo + 进入匹配
        cargo = Cargo(
            customer_id=customer_id,
            from_city=extracted["from_city"],
            from_address=extracted["from_address"],
            to_city=extracted["to_city"],
            to_address=extracted["to_address"],
            goods_name=extracted["goods_name"],
            weight_ton=float(extracted["weight_ton"]),
            truck_type_required=extracted.get("truck_type"),
            volume_cbm=extracted.get("volume_cbm"),
            load_time=extracted.get("load_time"),
            status="pending_match"
        )
        db.add(cargo)
        db.flush()
        
        # 触发多对多匹配
        await MatchingService.match_cargo(cargo.id, db)
        
        # 创建 follow_up (已进入匹配)
        follow_up = FollowUp(
            customer_id=customer_id,
            follow_type="cargo_pending_match",
            title=f"货源已收齐: {cargo.goods_name} {cargo.weight_ton}吨",
            content=f"从{cargo.from_city}到{cargo.to_city}的货源已进入匹配队列",
            marker=f"cargo:pending_match:{cargo.id}",
            status="open"
        )
        db.add(follow_up)
    
    @staticmethod
    async def _handle_driver_message(
        message: Message,
        classification: ClassificationResult,
        customer_id: int,
        db: Session
    ):
        """处理车源消息"""
        
        # 提取并验证字段
        extracted, missing = FieldExtractorService.extract_and_validate_vehicle(
            parsed_result=classification.parsed_result
        )
        
        if missing:
            # ❌ 字段不完整 → 追问，不创建对象
            follow_up = FollowUp(
                customer_id=customer_id,
                follow_type="session_missing",
                title=f"车源信息不完整 (缺: {', '.join(missing)})",
                content=FieldExtractorService.generate_ask_message(missing, "driver"),
                marker=f"vehicle:missing:{','.join(missing)}",
                status="open"
            )
            db.add(follow_up)
            await AutoReplyService.send_follow_up_message(customer_id, follow_up, db)
            return
        
        # ✅ 字段完整 → 创建 Driver + Vehicle + 进入匹配
        driver = db.query(Driver).filter(
            Driver.customer_id == customer_id,
            Driver.name == extracted.get("driver_name", "")
        ).first() or Driver(
            customer_id=customer_id,
            phone=extracted.get("phone"),
            wecom_id=message.wecom_from
        )
        db.add(driver)
        db.flush()
        
        # 创建 Vehicle（车辆）
        vehicle = Vehicle(
            driver_id=driver.id,
            plate_number=extracted["plate_number"],
            from_city=extracted["from_city"],
            to_city=extracted["to_city"],
            truck_type=extracted["truck_type"],
            capacity_ton=float(extracted["capacity_ton"]),
            status="available"
        )
        db.add(vehicle)
        db.flush()
        
        # 触发多对多匹配
        await MatchingService.match_driver(vehicle.id, db)
        
        follow_up = FollowUp(
            customer_id=customer_id,
            follow_type="vehicle_available",
            title=f"车辆已上线: {vehicle.plate_number}",
            content=f"从{vehicle.from_city}去{vehicle.to_city}的{vehicle.truck_type}已进入匹配",
            marker=f"vehicle:available:{vehicle.id}",
            status="open"
        )
        db.add(follow_up)
```

---

### 5. 多对多匹配服务调整

```python
# app/services/matching_service.py (修改)

class MatchingService:
    
    @staticmethod
    async def match_cargo(cargo_id: int, db: Session):
        """
        为货源找所有合适的车辆
        创建 N 个 MatchRecord (status=recommended)
        """
        cargo = db.query(Cargo).get(cargo_id)
        if not cargo or cargo.status not in ["collecting", "pending_match"]:
            return
        
        # 查询所有可用车辆
        available_vehicles = db.query(Vehicle).filter(
            Vehicle.status == "available"
        ).all()
        
        match_count = 0
        for vehicle in available_vehicles:
            score, reason, details = MatchingService._score(cargo, vehicle)
            
            if score < MatchingService.MIN_SCORE:
                continue
            
            # 检查是否已有此匹配记录（避免重复）
            existing = db.query(MatchRecord).filter(
                MatchRecord.cargo_id == cargo.id,
                MatchRecord.vehicle_id == vehicle.id,
                MatchRecord.status.in_(["recommended", "notified"])
            ).first()
            
            if existing:
                continue
            
            # 创建新匹配记录
            match_record = MatchRecord(
                cargo_id=cargo.id,
                vehicle_id=vehicle.id,  # ✅ 改为 vehicle_id
                score=score,
                reason=reason,
                details=details,
                status="recommended"
            )
            db.add(match_record)
            match_count += 1
        
        if match_count > 0:
            cargo.status = "pending_match"
            
            # 发送通知给司机
            await MatchingService._notify_vehicles(cargo.id, db)
    
    @staticmethod
    async def match_driver(vehicle_id: int, db: Session):
        """
        为车辆找所有待匹配的货源
        创建 N 个 MatchRecord (status=recommended)
        """
        vehicle = db.query(Vehicle).get(vehicle_id)
        if not vehicle or vehicle.status != "available":
            return
        
        # 查询所有待匹配货源
        pending_cargos = db.query(Cargo).filter(
            Cargo.status.in_(["collecting", "pending_match"])
        ).all()
        
        for cargo in pending_cargos:
            score, reason, details = MatchingService._score(cargo, vehicle)
            
            if score < MatchingService.MIN_SCORE:
                continue
            
            existing = db.query(MatchRecord).filter(
                MatchRecord.cargo_id == cargo.id,
                MatchRecord.vehicle_id == vehicle.id,
                MatchRecord.status.in_(["recommended", "notified"])
            ).first()
            
            if existing:
                continue
            
            match_record = MatchRecord(
                cargo_id=cargo.id,
                vehicle_id=vehicle.id,  # ✅ vehicle_id
                score=score,
                reason=reason,
                details=details,
                status="recommended"
            )
            db.add(match_record)
        
        db.commit()
        
        # 发送通知给司机
        await MatchingService._notify_vehicles(None, db, vehicle_id=vehicle_id)
    
    @staticmethod
    def _score(cargo: Cargo, vehicle: Vehicle) -> tuple[int, str, dict]:
        """
        计算匹配分数（逻辑保持不变，只改用 vehicle 参数）
        """
        score = 0
        details = {}
        
        # ... 现有评分逻辑，但改为使用 vehicle 的属性 ...
        
        return score, reason, details
    
    @staticmethod
    async def _notify_vehicles(cargo_id: int = None, db: Session = None, vehicle_id: int = None):
        """
        推送通知给司机
        """
        query = db.query(MatchRecord).filter(
            MatchRecord.status == "recommended"
        )
        
        if cargo_id:
            query = query.filter(MatchRecord.cargo_id == cargo_id)
        if vehicle_id:
            query = query.filter(MatchRecord.vehicle_id == vehicle_id)
        
        for match in query.all():
            # 构建消息
            cargo = match.cargo
            vehicle = match.vehicle
            driver = vehicle.driver
            
            msg_text = f"""
📦 新货源推荐 (匹配度: {match.score}分)

货物: {cargo.goods_name}
重量: {cargo.weight_ton}吨
装货: {cargo.from_city} {cargo.from_address}
卸货: {cargo.to_city} {cargo.to_address}
时间: {cargo.load_time}

👉 点击确认接单
"""
            
            # 发送企微消息
            await WeComClient.send_kf_text(
                receiver_id=driver.wecom_id,
                text=msg_text
            )
            
            # 更新匹配记录状态
            match.status = "notified"
            match.notified_at = datetime.utcnow()
        
        db.commit()
```

---

### 6. 后台关闭匹配的新 API

```python
# app/api/routes/admin.py (新增)

@router.post("/api/admin/matches/close-other-matches")
async def close_other_matches_for_cargo(
    cargo_id: int,
    keep_vehicle_id: int,
    db: Session = Depends(get_db),
    admin_user: str = Depends(get_admin_user)
):
    """
    后台人工关闭货源的其他匹配记录
    
    场景：热力图中看到货源有多个推荐司机，
         其中一个司机已确认接单，需要关闭其他推荐
    """
    
    # 找到所有关于此货源的其他匹配
    other_matches = db.query(MatchRecord).filter(
        MatchRecord.cargo_id == cargo_id,
        MatchRecord.vehicle_id != keep_vehicle_id,
        MatchRecord.status.in_(["recommended", "notified", "quoted"])
    ).all()
    
    for match in other_matches:
        match.status = "closed_by_admin"
        match.closed_by = admin_user
        match.close_reason = "其他司机已确认"
        match.closed_at = datetime.utcnow()
    
    # 更新货源状态
    cargo = db.query(Cargo).get(cargo_id)
    if cargo:
        cargo.status = "matched"  # 标记为已派单
    
    db.commit()
    
    return {
        "message": f"已关闭 {len(other_matches)} 个匹配记录",
        "cargo_id": cargo_id,
        "kept_vehicle_id": keep_vehicle_id
    }

@router.get("/api/admin/matches/by-cargo")
async def list_matches_for_cargo(
    cargo_id: int,
    db: Session = Depends(get_db)
):
    """查询某个货源的所有匹配记录"""
    
    matches = db.query(MatchRecord).filter(
        MatchRecord.cargo_id == cargo_id
    ).order_by(MatchRecord.score.desc()).all()
    
    return [
        {
            "id": m.id,
            "vehicle_id": m.vehicle_id,
            "driver_name": m.vehicle.driver.name,
            "plate_number": m.vehicle.plate_number,
            "score": m.score,
            "status": m.status,
            "reason": m.reason,
            "notified_at": m.notified_at,
            "confirmed_at": m.confirmed_at
        }
        for m in matches
    ]
```

---

## 迁移步骤

### 第 1 阶段：数据库迁移（1-2天）

1. 创建 `Vehicle` 表和关系
2. 从 `Driver` 迁移车辆数据到 `Vehicle`
3. 修改 `MatchRecord.driver_id` → `vehicle_id`
4. 更新索引

### 第 2 阶段：服务层重构（2-3天）

1. 新增 `FieldExtractorService`
2. 修改 `MessageIngestService._handle_*()` 流程
3. 修改 `MatchingService` 使用 `vehicle_id`
4. 删除或简化 `AutoReplyService`（只发追问，不发匹配通知）

### 第 3 阶段：API 和前端（2-3天）

1. 新增热力图 API
2. 新增后台关闭匹配 API
3. 前端热力图组件

### 第 4 阶段：测试和优化（1-2天）

1. 单测：字段提取、匹配评分
2. 集成测试：完整消息流
3. 性能测试：地理查询缓存

---

## 关键改进点

| 维度 | 旧方案 | 新方案 |
|------|--------|--------|
| **Driver 模型** | 混了车属性 | Driver 只存司机，车信息在 Vehicle |
| **MatchRecord** | 一对一 | **多对多** (vehicle_id) |
| **字段完整性检查** | 无 | FieldExtractorService 明确检查 |
| **追问时机** | 创建后追问 | **创建前追问**，字段完整才创建 |
| **多个推荐** | 一个货源只配一个司机 | **一个货源推给多个司机** |
| **后台体验** | 逐个检查通知 | **热力图 + 一键关闭** |
| **成本** | 所有都发通知 | 先推荐，司机确认后才发最终确认 |

