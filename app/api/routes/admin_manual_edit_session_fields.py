CARGO_MANUAL_FIELD_MAP = {
    "from_city": ["from_city"],
    "from_address": ["from_address"],
    "to_city": ["to_city"],
    "to_address": ["to_address"],
    "goods_name": ["goods_name"],
    "weight_ton": ["weight_ton"],
    "volume_cbm": ["volume_cbm"],
    "truck_type_required": ["truck_type", "truck_type_required"],
    "truck_length_required": ["truck_length", "truck_length_required"],
    "load_time": ["date", "load_time"],
    "status": ["status"],
}

DRIVER_MANUAL_FIELD_MAP = {
    "driver_name": ["driver_name"],
    "phone": ["phone"],
    "plate_number": ["plate_number"],
    "current_city": ["from_city", "current_city"],
    "current_address": ["from_address", "current_address"],
    "target_city": ["to_city", "target_city"],
    "target_address": ["to_address", "target_address"],
    "truck_type": ["truck_type"],
    "truck_length": ["truck_length"],
    "capacity_ton": ["capacity_ton", "weight_ton"],
    "available_time": ["date", "available_time"],
    "status": ["status"],
}
