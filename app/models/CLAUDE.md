[根目录](../../CLAUDE.md) > [app](../) > **models**

# 数据模型层

## 模块职责

SQLAlchemy ORM 声明式数据模型，定义数据库表结构、字段类型、关系和约束。

## 模型总览（15 个模型）

| 模型 | 表名 | 行数（估） | 职责 |
|------|------|-----------|------|
| `Customer` | `customers` | ~30 | 客户/货主，企微信息、信用等级、标签 |
| `Cargo` | `cargo` | ~32 | 货源信息，含状态流转 |
| `Driver` | `drivers` | ~108 | 司机信息，含 Vehicle 兼容性属性代理 |
| `Vehicle` | `vehicles` | ~44 | ⭐ 车辆实体，多对多匹配中间体 |
| `Message` | `messages` | ~36 | 消息入库，含分类、解析结果、训练标注 |
| `MatchRecord` | `match_records` | ~52 | ⭐ Cargo x Vehicle 多对多匹配记录 |
| `BusinessSession` | `business_sessions` | ~17 | 业务会话，JSON state 聚合 |
| `FollowUp` | `follow_ups` | ~23 | 跟进任务管理 |
| `GeoPoint` | `geo_points` | ~15 | 地点坐标缓存 |
| `GeoRoute` | `geo_routes` | ~15 | 驾车路线缓存 |
| `OperationLog` | `operation_logs` | ~10 | 操作日志 |
| `AILearningCandidate` | `ai_learning_candidates` | ~10 | AI 学习候选样本 |
| `WeComAuditState` | `wecom_audit_states` | ~10 | 会话存档同步状态 |
| `WeComGroupChat` | `wecom_group_chats` | ~10 | 企微客户群资料 |
| `WeComGroupMember` | `wecom_group_members` | ~10 | 群成员信息 |

## 入口与启动

`app/models/__init__.py` 统一导出所有 15 个模型。启动时 `init_db()` → `Base.metadata.create_all()` 自动建表。

## 关键关系

```
Customer ─1:N── Cargo
Customer ─1:N── Driver
Customer ─1:N── Message
Customer ─1:N── FollowUp

Driver ─1:N── Vehicle ⭐
Vehicle ─1:N── MatchRecord ⭐

Cargo ─1:N── MatchRecord ⭐

MatchRecord.cargo_id + MatchRecord.vehicle_id = 唯一匹配
```

## Mixin

`app/models/mixins.py` 提供 `TimestampMixin`，为所有模型添加 `created_at` 和 `updated_at` 字段。

## 架构说明：为什么引入 Vehicle

Driver 模型保留了对最新 Vehicle 的兼容性属性代理（`status`, `plate_number`, `truck_type` 等），使得旧代码可以逐步迁移而不中断。实际匹配以 Vehicle 实体为准（`MatchRecord.vehicle_id`）。

迁移脚本位于 `migrations/001_create_vehicle_table.sql` 和 `migrations/001_create_vehicle_table_sqlite.sql`。

## 相关文件清单

| 文件 | 职责 |
|------|------|
| `__init__.py` | 统一导出 |
| `mixins.py` | TimestampMixin |
| `customer.py` | Customer 模型 |
| `cargo.py` | Cargo 模型 |
| `driver.py` | Driver 模型（含兼容性代理） |
| `vehicle.py` | ⭐ Vehicle 模型 |
| `match_record.py` | ⭐ MatchRecord 多对多匹配 |
| `message.py` | Message 模型 |
| `business_session.py` | BusinessSession 模型 |
| `follow_up.py` | FollowUp 模型 |
| `geo_point.py` | GeoPoint 坐标缓存 |
| `geo_route.py` | GeoRoute 路线缓存 |
| `operation_log.py` | OperationLog |
| `ai_learning_candidate.py` | AI 学习候选 |
| `wecom_audit_state.py` | 存档同步状态 |
| `wecom_group_chat.py` | 群资料 |
| `wecom_group_member.py` | 群成员 |

## 变更记录 (Changelog)

- **2026-07-01**：初始模块文档，识别 15 个模型 + Vehicle 拆分架构
