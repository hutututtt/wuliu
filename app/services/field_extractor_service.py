# app/services/field_extractor_service.py

from typing import List, Tuple
from app.models import Cargo, Vehicle


class FieldExtractorService:
    """从分类结果中提取和验证字段"""

    # 货源必填字段
    CARGO_REQUIRED_FIELDS = [
        "from_city",
        "from_address",
        "to_city",
        "to_address",
        "goods_name",
        "weight_ton",
        "truck_type_required",
    ]

    # 车源必填字段
    VEHICLE_REQUIRED_FIELDS = [
        "from_city",
        "to_city",
        "truck_type",
        "capacity_ton",
        "plate_number",
    ]

    @staticmethod
    def extract_and_validate_cargo(
        parsed_result: dict,
        conversation_history: List[dict] = None,
        session_state: dict = None,
    ) -> Tuple[dict, List[str]]:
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

        # 3. 从对话历史补充
        if conversation_history:
            for msg in conversation_history[-5:]:  # 最近5条
                for field in FieldExtractorService.CARGO_REQUIRED_FIELDS:
                    if field not in extracted and field in msg.get("parsed_result", {}):
                        extracted[field] = msg["parsed_result"][field]
                        break

        # 4. 检查缺失
        missing = [
            f
            for f in FieldExtractorService.CARGO_REQUIRED_FIELDS
            if f not in extracted or not extracted[f]
        ]

        return extracted, missing

    @staticmethod
    def extract_and_validate_vehicle(
        parsed_result: dict,
        conversation_history: List[dict] = None,
        session_state: dict = None,
    ) -> Tuple[dict, List[str]]:
        """
        提取并验证车源字段

        返回：(extracted_fields, missing_fields)
        """
        extracted = {}

        for field in FieldExtractorService.VEHICLE_REQUIRED_FIELDS:
            value = parsed_result.get(field)
            if value:
                extracted[field] = value

        # 从 session_state 补充
        if session_state:
            for field in ["from_city", "to_city"]:
                if field not in extracted and field in session_state:
                    extracted[field] = session_state[field]

        # 从对话历史补充
        if conversation_history:
            for msg in conversation_history[-5:]:
                for field in FieldExtractorService.VEHICLE_REQUIRED_FIELDS:
                    if field not in extracted and field in msg.get("parsed_result", {}):
                        extracted[field] = msg["parsed_result"][field]
                        break

        # 检查缺失
        missing = [
            f
            for f in FieldExtractorService.VEHICLE_REQUIRED_FIELDS
            if f not in extracted or not extracted[f]
        ]

        return extracted, missing

    @staticmethod
    def generate_ask_message(
        missing_fields: List[str], cargo_or_driver: str = "cargo"
    ) -> str:
        """生成自动追问文案"""
        field_names = {
            # 货源
            "from_city": "装货地的城市",
            "from_address": "装货地的具体位置",
            "to_city": "卸货地的城市",
            "to_address": "卸货地的具体位置",
            "goods_name": "货物名称是什么",
            "weight_ton": "货的重量(吨)",
            "truck_type_required": "需要什么车型",
            # 车源
            "plate_number": "车牌号",
            "truck_type": "车型",
            "capacity_ton": "车的载重(吨)",
        }

        fields_text = "、".join(
            field_names.get(f, f) for f in missing_fields[:3]  # 最多问3个
        )

        if cargo_or_driver == "cargo":
            return f"亲，为了给您找到最合适的司机，还需要确认一下{fields_text}呢❤️"
        else:
            return f"亲，为了给您安排最适合的货源，还需要确认一下{fields_text}呢❤️"

    @staticmethod
    def is_cargo_complete(cargo: Cargo) -> bool:
        """检查货源是否字段完整"""
        return all(
            [
                cargo.from_city,
                cargo.from_address,
                cargo.to_city,
                cargo.to_address,
                cargo.goods_name,
                cargo.weight_ton,
                cargo.truck_type_required,
            ]
        )

    @staticmethod
    def is_vehicle_complete(vehicle: Vehicle) -> bool:
        """检查车辆是否字段完整"""
        return all(
            [
                vehicle.current_city,
                vehicle.target_city,
                vehicle.truck_type,
                vehicle.capacity_ton,
                vehicle.plate_number,
            ]
        )
