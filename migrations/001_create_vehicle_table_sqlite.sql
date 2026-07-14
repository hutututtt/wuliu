-- SQLite 数据库迁移脚本
-- 阶段 1：创建 Vehicle 表，将 Driver 的车属性迁移到 Vehicle

-- 1. 创建 vehicles 表
CREATE TABLE IF NOT EXISTS vehicles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    driver_id INTEGER NOT NULL,
    plate_number VARCHAR(32),
    truck_type VARCHAR(64),
    truck_length VARCHAR(64),
    capacity_ton DECIMAL(10, 2),
    current_city VARCHAR(64),
    current_address VARCHAR(255),
    target_city VARCHAR(64),
    target_address VARCHAR(255),
    status VARCHAR(32) DEFAULT 'available',
    available_time DATETIME,
    remark TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (driver_id) REFERENCES drivers(id)
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_vehicle_driver_status ON vehicles(driver_id, status);
CREATE INDEX IF NOT EXISTS idx_vehicle_plate_number ON vehicles(plate_number);
CREATE INDEX IF NOT EXISTS idx_vehicle_truck_type ON vehicles(truck_type);
CREATE INDEX IF NOT EXISTS idx_vehicle_current_city ON vehicles(current_city);
CREATE INDEX IF NOT EXISTS idx_vehicle_target_city ON vehicles(target_city);
CREATE INDEX IF NOT EXISTS idx_vehicle_status ON vehicles(status);

-- 2. 从 drivers 表迁移数据到 vehicles
INSERT INTO vehicles (
    driver_id,
    plate_number,
    truck_type,
    truck_length,
    capacity_ton,
    current_city,
    current_address,
    target_city,
    target_address,
    status,
    available_time,
    remark,
    created_at,
    updated_at
)
SELECT
    id,
    plate_number,
    truck_type,
    truck_length,
    capacity_ton,
    current_city,
    current_address,
    target_city,
    target_address,
    status,
    available_time,
    remark,
    created_at,
    updated_at
FROM drivers
WHERE plate_number IS NOT NULL;

-- 3. 重建 match_records 表（SQLite 不支持直接修改外键）
-- 3.1 创建临时表
CREATE TABLE match_records_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cargo_id INTEGER NOT NULL,
    vehicle_id INTEGER NOT NULL,
    score DECIMAL(5, 2) DEFAULT 0,
    reason TEXT,
    details JSON,
    status VARCHAR(32) DEFAULT 'recommended',
    recommended_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    notified_at DATETIME,
    confirmed_at DATETIME,
    closed_at DATETIME,
    closed_by VARCHAR(128),
    close_reason VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (cargo_id) REFERENCES cargo(id),
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id)
);

-- 3.2 迁移旧数据：将 driver_id 映射到 vehicle_id
INSERT INTO match_records_new (
    id,
    cargo_id,
    vehicle_id,
    score,
    reason,
    details,
    status,
    recommended_at,
    notified_at,
    confirmed_at,
    closed_at,
    closed_by,
    close_reason,
    created_at,
    updated_at
)
SELECT
    mr.id,
    mr.cargo_id,
    COALESCE(v.id, mr.driver_id) as vehicle_id,  -- 如果找到对应车辆则用 vehicle_id，否则用原 driver_id
    mr.score,
    mr.reason,
    mr.details,
    COALESCE(mr.status, 'recommended') as status,
    mr.created_at as recommended_at,
    NULL as notified_at,
    NULL as confirmed_at,
    NULL as closed_at,
    NULL as closed_by,
    NULL as close_reason,
    mr.created_at,
    mr.updated_at
FROM match_records mr
LEFT JOIN vehicles v ON v.driver_id = mr.driver_id AND v.id = (
    SELECT MIN(id) FROM vehicles WHERE driver_id = mr.driver_id
);

-- 3.3 删除旧表并重命名新表
DROP TABLE match_records;
ALTER TABLE match_records_new RENAME TO match_records;

-- 3.4 创建索引
CREATE INDEX IF NOT EXISTS idx_match_cargo ON match_records(cargo_id);
CREATE INDEX IF NOT EXISTS idx_match_vehicle ON match_records(vehicle_id);
CREATE INDEX IF NOT EXISTS idx_match_status ON match_records(status);
CREATE INDEX IF NOT EXISTS idx_match_cargo_status ON match_records(cargo_id, status);
CREATE INDEX IF NOT EXISTS idx_match_vehicle_status ON match_records(vehicle_id, status);
CREATE INDEX IF NOT EXISTS idx_match_cargo_vehicle ON match_records(cargo_id, vehicle_id);

-- 4. 重建 drivers 表（删除车辆属性）
-- 4.1 创建新表
CREATE TABLE drivers_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL,
    driver_name VARCHAR(128),
    phone VARCHAR(32),
    credit_level VARCHAR(32) DEFAULT 'B',
    remark TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

-- 4.2 迁移数据
INSERT INTO drivers_new (
    id,
    customer_id,
    driver_name,
    phone,
    credit_level,
    remark,
    created_at,
    updated_at
)
SELECT
    id,
    customer_id,
    driver_name,
    phone,
    'B' as credit_level,
    remark,
    created_at,
    updated_at
FROM drivers;

-- 4.3 删除旧表并重命名
DROP TABLE drivers;
ALTER TABLE drivers_new RENAME TO drivers;

-- 4.4 创建索引
CREATE INDEX IF NOT EXISTS idx_driver_customer ON drivers(customer_id);
CREATE INDEX IF NOT EXISTS idx_driver_phone ON drivers(phone);
