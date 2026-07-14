-- 数据库迁移脚本
-- 阶段 1：创建 Vehicle 表，将 Driver 的车属性迁移到 Vehicle

-- 1. 创建 vehicles 表
CREATE TABLE vehicles (
    id INT PRIMARY KEY AUTO_INCREMENT,
    driver_id INT NOT NULL,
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
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (driver_id) REFERENCES drivers(id),
    INDEX idx_driver_status (driver_id, status),
    INDEX idx_plate_number (plate_number),
    INDEX idx_truck_type (truck_type),
    INDEX idx_current_city (current_city),
    INDEX idx_target_city (target_city)
);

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

-- 3. 修改 match_records 表：driver_id → vehicle_id
ALTER TABLE match_records
    DROP FOREIGN KEY match_records_ibfk_2,
    CHANGE COLUMN driver_id vehicle_id INT NOT NULL,
    ADD CONSTRAINT match_records_ibfk_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(id);

-- 4. 添加新字段到 match_records
ALTER TABLE match_records
    ADD COLUMN status VARCHAR(32) DEFAULT 'recommended' AFTER score,
    ADD COLUMN recommended_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN notified_at DATETIME,
    ADD COLUMN confirmed_at DATETIME,
    ADD COLUMN closed_at DATETIME,
    ADD COLUMN closed_by VARCHAR(128),
    ADD COLUMN close_reason VARCHAR(255),
    ADD INDEX idx_status (status),
    ADD INDEX idx_cargo_vehicle (cargo_id, vehicle_id);

-- 5. 从 drivers 表删除车辆属性
ALTER TABLE drivers
    DROP COLUMN status,
    DROP COLUMN plate_number,
    DROP COLUMN truck_type,
    DROP COLUMN truck_length,
    DROP COLUMN capacity_ton,
    DROP COLUMN current_city,
    DROP COLUMN current_address,
    DROP COLUMN target_city,
    DROP COLUMN target_address,
    DROP COLUMN available_time,
    ADD COLUMN credit_level VARCHAR(32) DEFAULT 'B';

-- 6. 优化索引
CREATE INDEX idx_match_cargo_status ON match_records(cargo_id, status);
CREATE INDEX idx_match_vehicle_status ON match_records(vehicle_id, status);
CREATE INDEX idx_vehicle_status ON vehicles(status);
