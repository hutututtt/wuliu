import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

IGNORE_WORDS = {"收到", "好的", "好", "嗯", "谢谢", "哈哈"}
NON_BUSINESS_PATTERNS = (
    "什么意思",
    "表情包",
    "车模",
    "划算不",
    "天气不错",
    "今天天气",
    "旅游",
    "喝酒",
    "吃饭",
)
EXACT_CONFIRM_WORDS = {"可以", "行", "没问题", "同意", "走吧"}
CONFIRM_PHRASES = {"确认", "定了", "接了", "能接"}
COMPLETE_PHRASES = {
    "卸完",
    "卸好了",
    "已卸货",
    "卸货完成",
    "送达",
    "已送达",
    "签收",
    "已签收",
    "完成了",
    "已完成",
}
CANCEL_PHRASES = {
    "不要了",
    "那个不要了",
    "这票不要了",
    "刚才那个不要了",
    "不发了",
    "不走了",
    "先不走",
    "先不走了",
    "暂时不走",
    "货不发",
    "货取消",
    "取消发货",
    "取消这票",
    "这票取消",
    "暂时不发",
    "车坏了",
    "去不了了",
    "不去了",
    "车不去",
    "临时有事",
    "不能去了",
}
REJECT_PHRASES = {
    "不可以",
    "不行",
    "不能",
    "没法",
    "不要",
    "接不了",
    "不接",
    "算了",
}
DEFAULT_TRUCK_WORDS = {
    "高栏",
    "平板",
    "冷藏",
    "厢车",
    "箱货",
    "半挂",
    "爬梯",
    "低板",
    "栏板",
    "小面",
    "微面",
    "小面包",
    "面包车",
}
DEFAULT_GOODS_WORDS = {
    "钢卷",
    "钢材",
    "设备",
    "木材",
    "煤",
    "水果",
    "蔬菜",
    "普货",
    "矿泉水",
    "废铁渣",
    "废铁",
    "水泥",
    "搬家",
    "重废",
    "优质重废",
    "优质",
    "特级",
    "一级剪料",
    "剪料",
    "压块",
    "架管",
    "钢板料",
    "钢筋段",
    "破碎料",
    "小料",
    "颗粒",
}
CARGO_ACTION_HINTS = {
    "需要拉",
    "需要车",
    "叫车",
    "找车",
    "发货",
    "装车",
    "拉货",
    "搬家",
    "有货",
}
DRIVER_HINTS = {"空车", "有车", "找货", "顺路", "回程", "车在", "去"}
LOCATION_REFERENCE_VALUES = {
    "不变",
    "老地方",
    "还是老地方",
    "原地方",
    "原来的地方",
    "原装货地",
    "原装货点",
    "原地址",
    "原来的地址",
    "原地",
}
UPDATE_INTENT_WORDS = (
    "改",
    "换成",
    "换到",
    "换去",
    "改跑",
    "换跑",
    "改走",
    "换走",
    "变成",
    "别去",
    "不要去",
    "不去",
    "不发往",
    "老地方",
    "不变",
)
DEFAULT_CITY_WORDS = {
    "临汾",
    "郑州",
    "渭南",
    "运城",
    "西安",
    "侯马",
    "太原",
    "翼城",
    "北京",
    "天津",
    "上海",
    "广州",
    "深圳",
}
CITY_WORDS_PATH = Path("data/city_words.txt")
TRUCK_WORDS_PATH = Path("data/truck_words.txt")
GOODS_WORDS_PATH = Path("data/goods_words.txt")
SITE_WORDS_PATH = Path("data/site_words.txt")
DEFAULT_SITE_WORDS = {
    "建龙",
    "高义",
    "晋钢",
    "龙钢",
    "立恒",
    "建邦",
    "建帮",
    "太行货场",
    "天铁",
}
TIME_WORDS = {
    "今天": 0,
    "明天": 1,
    "后天": 2,
}
FUZZY_REGION_DESTINATIONS = {
    "沪苏杭",
    "江浙沪",
    "珠三角",
    "长三角",
}


@dataclass(frozen=True)
class ClassificationResult:
    classification: str
    parsed_result: dict
    meta: dict | None = None


class MessageClassifier:
    weight_pattern = re.compile(r"(?P<value>\d+(?:\.\d+)?)\s*(?:来|多|几|左右|上下)?\s*(?:吨|顿|炖)")
    volume_pattern = re.compile(r"(?P<value>\d+(?:\.\d+)?)\s*(?:方|立方|m3|M3|cbm|CBM)")
    truck_length_pattern = re.compile(
        r"(?P<major>\d{1,2})(?:\s*米\s*(?P<minor>\d{1,2})(?!\d)|\.(?P<decimal>\d{1,2})\s*(?:米|m|M)|\s*(?:米|m|M))"
    )
    route_pattern = re.compile(
        r"(?P<from>[\u4e00-\u9fa5]{2,8})\s*(?P<sep>到|去|发往|至|->|—+|－+|-+)\s*(?P<to>[\u4e00-\u9fa5]{2,8})"
    )
    labeled_from_pattern = re.compile(
        r"(?:装货地|装货|起点|出发地)[:：\s]*(?P<city>[\u4e00-\u9fa5]{2,8})"
    )
    labeled_to_pattern = re.compile(
        r"(?:卸货地|卸货|终点|目的地)[:：\s]*(?P<city>[\u4e00-\u9fa5]{2,8})"
    )
    labeled_from_address_pattern = re.compile(
        r"(?:装货详细地址|装货地址|装货点|出发地址|当前位置|车在|现在在)[:：\s]*(?P<address>[^，,。、；;\n]+)"
    )
    labeled_to_address_pattern = re.compile(
        r"(?:卸货详细地址|卸货地址|卸货点|目的地详细|目的地址|去向地址)[:：\s]*(?P<address>[^，,。、；;\n]+)"
    )
    phone_pattern = re.compile(r"(?<!\d)(1[3-9]\d(?:[\s-]?\d){8})(?!\d)")
    plate_pattern = re.compile(r"[\u4e00-\u9fa5][A-Z][A-Z0-9]{5,6}")
    nationwide_pattern = re.compile(r"全国(?:可去|都可去|都能去|可跑|都可跑|都能跑)")
    nearby_destination_pattern = re.compile(
        r"(?P<destination>(?:周边|附近|周围)(?:县市|城市|地区)?)(?:随时)?(?:可以|可去|可跑|都行|都可以)?"
    )
    loose_driver_city_pattern = re.compile(r"(?P<city>[\u4e00-\u9fa5]{2,8})这边有车")
    return_trip_city_pattern = re.compile(
        r"(?:回程车?|返程车?)\s*(?P<city>[\u4e00-\u9fa5]{2,8})|(?P<prefix_city>[\u4e00-\u9fa5]{2,8})(?:回程|返程)"
    )
    batch_item_pattern = re.compile(
        r"(?P<from>[\u4e00-\u9fa5A-Za-z0-9]{2,20})\s*(?:到|至|—|-|->)\s*(?P<to>[\u4e00-\u9fa5A-Za-z0-9]{2,20})"
        r"(?P<tail>.*?)(?=(?:\n|$|[\u4e00-\u9fa5A-Za-z0-9]{2,20}\s*(?:到|至|—|-|->)))",
        re.S,
    )
    price_only_pattern = re.compile(
        r"^(?:(?:报价|运费|价格)\s*)?(?:给到\s*)?"
        r"(?:\d+(?:\.\d+)?|[一二三四五六七八九十百千万两]+)\s*"
        r"(?:元|块|千)?\s*(?:能走|可以|行)?$"
    )

    def classify(self, text: str | None) -> ClassificationResult:
        normalized = (text or "").strip()
        destination_change = self._extract_update_city(normalized)
        update_fields = self._extract_update_fields(normalized)
        is_update_intent = self._looks_like_update_intent(normalized)
        if not normalized or normalized in IGNORE_WORDS:
            return ClassificationResult("ignore", {})
        if self.price_only_pattern.fullmatch(normalized) and not self.phone_pattern.search(
            normalized
        ):
            return ClassificationResult("chat", {})
        if self._looks_like_non_business_chat(normalized):
            return ClassificationResult("chat", {})
        if is_update_intent and (destination_change or update_fields):
            parsed: dict[str, Any] = dict(update_fields)
            if batch_item_index := self._extract_batch_item_reference(normalized):
                parsed["_batch_item_index"] = batch_item_index
            if destination_change and not self._destination_change_is_vehicle_spec(destination_change):
                parsed["to_city"] = destination_change
            if weight_match := self.weight_pattern.search(normalized):
                parsed["weight_ton"] = parsed.get("weight_ton") or float(weight_match.group("value"))
            return ClassificationResult("update", parsed)
        if multi_vehicle_result := self._classify_multi_vehicle_message(normalized):
            return multi_vehicle_result
        if batch_result := self._classify_batch_message(normalized):
            return batch_result
        if any(word in normalized for word in CANCEL_PHRASES):
            return ClassificationResult("cancel", {"cancelled": True, "reason": normalized})
        if (
            any(word in normalized for word in REJECT_PHRASES)
            and not is_update_intent
            and not self._looks_like_question_not_rejection(normalized)
        ):
            return ClassificationResult("reject", {"rejected": True, "reason": normalized})
        if any(word in normalized for word in COMPLETE_PHRASES) and not (
            self._looks_like_driver_available_after_unload(normalized)
        ):
            return ClassificationResult("complete", {"completed": True, "reason": normalized})
        if normalized in EXACT_CONFIRM_WORDS or any(
            word in normalized for word in CONFIRM_PHRASES
        ):
            return ClassificationResult("confirm", {"confirmed": True})
        parsed: dict = {}
        if phone_match := self.phone_pattern.search(normalized):
            parsed["phone"] = self._normalize_phone(phone_match.group(1))
        if plate_match := self.plate_pattern.search(normalized.upper()):
            parsed["plate_number"] = plate_match.group(0)
        if destination_change:
            parsed["to_city"] = destination_change
        elif destination := self._extract_destination_update(normalized):
            parsed["to_city"] = destination

        if not parsed.get("to_city") and (route_match := self.route_pattern.search(normalized)):
            from_city = self._clean_route_endpoint(route_match.group("from"))
            to_city = self._clean_route_endpoint(route_match.group("to"))
            if not self._looks_like_false_route(
                from_city, to_city, route_match.group("sep"), normalized, route_match
            ):
                parsed["from_city"] = from_city
                parsed["to_city"] = self._strip_site_tail(to_city)
                if self._looks_like_site_name(to_city):
                    parsed["to_address"] = self._strip_site_tail(to_city)

        if from_match := self.labeled_from_pattern.search(normalized):
            from_city = self._clean_city(from_match.group("city"))
            if not self._is_location_reference(from_city):
                parsed["from_city"] = from_city
        if not parsed.get("to_city") and (to_match := self.labeled_to_pattern.search(normalized)):
            parsed["to_city"] = self._clean_city(to_match.group("city"))
        if not parsed.get("to_city") and (
            explicit_destination := self._extract_explicit_destination(normalized)
        ):
            parsed["to_city"] = explicit_destination
        if fuzzy_destination := self._extract_fuzzy_region_destination(normalized):
            parsed["to_address"] = fuzzy_destination
            parsed.pop("to_city", None)
        if destination_with_area := self._extract_destination_with_area(normalized):
            destination_city, destination_address = destination_with_area
            parsed["to_city"] = parsed.get("to_city") or destination_city
            parsed["to_address"] = parsed.get("to_address") or destination_address
        self._normalize_site_locations(parsed)
        if from_address := self._extract_labeled_address(
            normalized, self.labeled_from_address_pattern
        ):
            parsed["from_address"] = from_address
        if to_address := self._extract_labeled_address(
            normalized, self.labeled_to_address_pattern
        ):
            parsed["to_address"] = to_address

        if weight_match := self.weight_pattern.search(normalized):
            parsed["weight_ton"] = float(weight_match.group("value"))
        elif route_match := re.search(r"(?P<value>\d{2,3})(?=\s*(?:车|多车|高栏|低栏|平板|厢车|箱货)?$)", normalized):
            if not any(keyword in normalized for keyword in ("运费", "报价", "价格", "元", "块")):
                raw_weight_value = route_match.group("value")
                weight_value = float(raw_weight_value)
                if (
                    10 <= weight_value <= 300
                    and not self._normalize_compact_truck_length(raw_weight_value)
                ):
                    parsed["weight_ton"] = weight_value

        if volume_match := self.volume_pattern.search(normalized):
            parsed["volume_cbm"] = float(volume_match.group("value"))

        if length_match := self.truck_length_pattern.search(normalized):
            parsed["truck_length"] = self._format_truck_length(length_match)
        self._fill_loose_numeric_specs(normalized, parsed)

        for word, offset in TIME_WORDS.items():
            if word in normalized:
                parsed["relative_day"] = word
                parsed["date"] = (
                    datetime.now(UTC).date() + timedelta(days=offset)
                ).isoformat()
                break
        if not parsed.get("relative_day") and any(
            word in normalized for word in ("随时", "随时发车", "随时可走", "随时能走")
        ):
            parsed["relative_day"] = "随时"
            parsed["date"] = datetime.now(UTC).date().isoformat()

        self._drop_location_references(parsed)
        if self._looks_like_destination_update(normalized, parsed):
            return ClassificationResult("update", parsed)

        if compact_spec := self._extract_compact_truck_spec(normalized):
            compact_length, compact_type = compact_spec
            parsed["truck_length"] = parsed.get("truck_length") or compact_length
            parsed["truck_type"] = compact_type

        for word in sorted(load_truck_words(), key=len, reverse=True):
            if word in normalized:
                if split_word := self._split_compact_truck_word(word):
                    split_length, split_type = split_word
                    parsed["truck_length"] = parsed.get("truck_length") or split_length
                    parsed["truck_type"] = parsed.get("truck_type") or split_type
                else:
                    parsed["truck_type"] = parsed.get("truck_type") or word
                break

        if self.nationwide_pattern.search(normalized):
            parsed["to_city"] = parsed.get("to_city") or "全国"
        if not parsed.get("to_city") and not parsed.get("to_address") and (
            nearby_match := self.nearby_destination_pattern.search(normalized)
        ):
            parsed["to_city"] = nearby_match.group("destination")

        if (parsed.get("truck_type") or parsed.get("truck_length")) and not (
            parsed.get("from_city") and parsed.get("to_city")
        ):
            cities = self._extract_city_words(normalized)
            if len(cities) >= 2:
                parsed["from_city"] = parsed.get("from_city") or cities[0]
                if not self._multi_site_candidate(parsed.get("to_address")):
                    parsed["to_city"] = parsed.get("to_city") or cities[-1]
            elif len(cities) == 1 and not parsed.get("from_city"):
                parsed["from_city"] = cities[0]
        if not parsed.get("from_city") and (from_city := self._city_from_address(parsed.get("from_address"))):
            parsed["from_city"] = from_city
        elif parsed.get("from_address") and (
            from_city := self._city_from_address(parsed.get("from_address"))
        ):
            parsed["from_city"] = from_city
        if not parsed.get("from_city") and (
            loose_driver_match := self.loose_driver_city_pattern.search(normalized)
        ):
            parsed["from_city"] = self._clean_city(loose_driver_match.group("city"))
        if return_trip_match := self.return_trip_city_pattern.search(normalized):
            city = return_trip_match.group("city") or return_trip_match.group("prefix_city")
            if city:
                parsed["to_city"] = parsed.get("to_city") or self._clean_city(city)
        if not parsed.get("from_city"):
            cities = self._extract_city_words(normalized)
            if len(cities) == 1 and any(hint in normalized for hint in ("有车", "空车", "找货", "回程")):
                parsed["from_city"] = cities[0]

        for word in sorted(load_goods_words(), key=len, reverse=True):
            if word in normalized:
                parsed["goods_name"] = word
                break

        has_cargo_hint = self._has_cargo_action_hint(normalized)
        if has_cargo_hint:
            self._fill_loose_cargo_fields(normalized, parsed)
            if not parsed.get("goods_name"):
                if goods_name := self._extract_goods_name(normalized):
                    parsed["goods_name"] = goods_name

        has_truck = parsed.get("truck_type") or parsed.get("truck_length")
        has_address = parsed.get("from_address") or parsed.get("to_address")
        has_cargo = parsed.get("goods_name") or parsed.get("weight_ton") or parsed.get("volume_cbm")
        has_driver_hint = self._has_driver_availability_hint(normalized)
        if has_cargo and not has_driver_hint and not parsed.get("from_address"):
            self._fill_loose_cargo_fields(normalized, parsed)
            has_address = parsed.get("from_address") or parsed.get("to_address")
        if has_cargo and not has_truck and not (parsed.get("from_city") and parsed.get("to_city")):
            cities = self._extract_city_words(normalized)
            if len(cities) >= 2:
                parsed["from_city"] = parsed.get("from_city") or cities[0]
                if not self._multi_site_candidate(parsed.get("to_address")):
                    parsed["to_city"] = parsed.get("to_city") or cities[-1]
        self._normalize_site_locations(parsed)
        self._drop_location_references(parsed)
        self._normalize_fuzzy_region_destination(parsed)
        self._drop_origin_leaked_destination_address(parsed)
        if parsed.get("from_city") and self._same_city(parsed.get("to_city"), parsed["from_city"]):
            parsed.pop("to_city", None)
        if self._multi_site_candidate(parsed.get("to_address")):
            parsed.pop("to_city", None)

        is_short_still_destination = bool(
            re.fullmatch(r"还是(?:去|到)[\u4e00-\u9fa5]{2,8}", normalized)
        )
        if is_short_still_destination or is_update_intent or any(
            keyword in normalized for keyword in ("上次", "之前")
        ):
            if destination_change or (city := self._extract_update_city(normalized)):
                city = destination_change or city
                parsed["to_city"] = city
            self._drop_location_references(parsed)
            return ClassificationResult("update", parsed)

        if has_cargo_hint and (
            has_cargo
            or parsed.get("phone")
            or parsed.get("from_city")
            or parsed.get("from_address")
        ):
            return ClassificationResult("cargo", parsed)
        if (has_truck or (has_address and has_driver_hint)) and (
            has_driver_hint or not has_cargo
        ):
            return ClassificationResult("driver", parsed)
        if parsed.get("to_city") and any(hint in normalized for hint in ("回程", "返程")):
            return ClassificationResult("driver", parsed)
        if parsed.get("from_city") and any(hint in normalized for hint in ("有车", "空车", "找货", "回程")):
            return ClassificationResult("driver", parsed)
        if parsed.get("plate_number"):
            return ClassificationResult("driver", parsed)
        if has_cargo or parsed.get("from_city") or parsed.get("to_city"):
            return ClassificationResult("cargo", parsed)
        if parsed.get("date") or parsed.get("phone"):
            return ClassificationResult("update", parsed)

        return ClassificationResult("chat", parsed)

    def _classify_multi_vehicle_message(self, normalized: str) -> ClassificationResult | None:
        plate_matches = list(self.plate_pattern.finditer(normalized.upper()))
        if len(plate_matches) < 2:
            return None
        if not any(token in normalized for token in ("两台", "多台", "几台", "台车", "辆车", "一台", "一辆")):
            return None
        items: list[dict[str, Any]] = []
        for index, match in enumerate(plate_matches):
            start = match.start()
            end = plate_matches[index + 1].start() if index + 1 < len(plate_matches) else len(normalized)
            segment = normalized[start:end].strip(" ，,。、；;：:")
            if not segment:
                continue
            parsed = self.classify(segment)
            if parsed.classification != "driver" or not parsed.parsed_result:
                continue
            items.append(
                {
                    "classification": "driver",
                    "parsed_result": parsed.parsed_result,
                    "text": segment,
                }
            )
        if len(items) < 2:
            return None
        return ClassificationResult(
            "driver",
            {
                "batch_items": items,
                "batch_count": len(items),
                "batch_message": True,
            },
            {"parse_source": "batch_message"},
        )

    def _classify_batch_message(self, normalized: str) -> ClassificationResult | None:
        lines = [line.strip() for line in normalized.splitlines() if line.strip()]
        if len(lines) < 2:
            lines = self._split_inline_batch_lines(normalized)
        if len(lines) < 2:
            return None
        shared_fields = self._extract_shared_batch_fields(normalized, lines)
        item_count = 0
        parsed_items: list[dict[str, Any]] = []
        for line in lines:
            if len(line) < 6:
                continue
            if not self._looks_like_batch_business_line(line):
                continue
            result = self.classify(line) if line != normalized else None
            if result and result.classification in {"cargo", "driver", "update"}:
                parsed_result = {
                    **shared_fields,
                    **(result.parsed_result or {}),
                }
                self._apply_batch_route_locations(line, parsed_result)
                item_count += 1
                parsed_items.append(
                    {
                        "classification": result.classification,
                        "parsed_result": parsed_result,
                        "text": line,
                    }
                )
        if item_count >= 2:
            item_classes = {item["classification"] for item in parsed_items}
            if {"cargo", "driver"}.issubset(item_classes):
                combined_classification = "mixed"
            else:
                combined_classification = "cargo"
                if (
                    sum(1 for item in parsed_items if item["classification"] == "driver")
                    > item_count / 2
                ):
                    combined_classification = "driver"
            return ClassificationResult(
                combined_classification,
                {
                    "batch_items": parsed_items,
                    "batch_count": item_count,
                    "batch_message": True,
                },
                {"parse_source": "batch_message"},
            )
        return None

    @classmethod
    def _extract_shared_batch_fields(cls, normalized: str, lines: list[str]) -> dict[str, Any]:
        shared: dict[str, Any] = {}
        business_lines = [line for line in lines if cls._looks_like_batch_business_line(line)]
        non_business_lines = [line for line in lines if line not in business_lines]
        search_text = "\n".join(non_business_lines) or normalized
        phone_matches = cls.phone_pattern.findall(search_text)
        if len(phone_matches) == 1:
            shared["phone"] = cls._normalize_phone(phone_matches[0])
        elif not phone_matches:
            all_matches = cls.phone_pattern.findall(normalized)
            unique = {cls._normalize_phone(match) for match in all_matches}
            if len(unique) == 1:
                shared["phone"] = unique.pop()
        return shared

    @classmethod
    def _apply_batch_route_locations(cls, line: str, parsed: dict[str, Any]) -> None:
        parts = re.split(r"\s*(?:到|至|发往|->|—+|－+|-+)\s*", line, maxsplit=1)
        if len(parts) != 2:
            return
        from_text = cls._normalize_site_name(parts[0])
        to_text = cls._extract_batch_destination(parts[1])
        if from_text:
            parsed["from_address"] = from_text
            if from_city := cls._city_from_address(from_text):
                parsed["from_city"] = from_city
            elif from_text in load_city_words():
                parsed["from_city"] = from_text
            else:
                parsed.pop("from_city", None)
        if to_text:
            parsed["to_address"] = to_text
            if cls._looks_like_site_name(to_text):
                parsed.pop("to_city", None)
            elif to_city := cls._city_from_address(to_text):
                parsed["to_city"] = to_city
            elif to_text in load_city_words():
                parsed["to_city"] = to_text
            else:
                parsed.pop("to_city", None)

    @classmethod
    def _extract_batch_destination(cls, value: str) -> str | None:
        text = cls.phone_pattern.sub(" ", value)
        text = cls.weight_pattern.sub(" ", text)
        text = cls.volume_pattern.sub(" ", text)
        text = cls.truck_length_pattern.sub(" ", text)
        tokens = [token for token in re.split(r"[\s,，;；]+", text.strip()) if token]
        destinations: list[str] = []
        goods_words = set(load_goods_words())
        truck_words = set(load_truck_words())
        for token in tokens:
            cleaned = cls._normalize_site_name(token)
            if not cleaned:
                continue
            if cleaned in truck_words or cleaned in goods_words:
                break
            if any(word in cleaned for word in TIME_WORDS):
                break
            destinations.append(cleaned)
            if not cls._looks_like_site_name(cleaned) and cleaned not in load_city_words():
                break
        if not destinations:
            return None
        return " ".join(destinations)

    @staticmethod
    def _normalize_phone(value: str) -> str:
        return re.sub(r"\D", "", value)

    @staticmethod
    def _looks_like_batch_business_line(value: str) -> bool:
        if re.search(r"(?:到|至|—|-|->)", value):
            return True
        has_truck = any(word in value for word in load_truck_words()) or bool(
            MessageClassifier.truck_length_pattern.search(value)
        )
        has_driver_hint = any(hint in value for hint in DRIVER_HINTS)
        has_city = any(city in value for city in load_city_words())
        return bool(has_truck and (has_driver_hint or has_city))

    @staticmethod
    def _split_inline_batch_lines(value: str) -> list[str]:
        text = re.sub(r"[；;，,]+", " ", value.strip())
        if len(re.findall(r"[\u4e00-\u9fa5A-Za-z0-9]{2,16}\s*(?:到|至|—|-|->)", text)) < 2:
            return [value.strip()] if value.strip() else []
        with_breaks = re.sub(
            r"(?<=[\d吨车])\s*(?=[\u4e00-\u9fa5A-Za-z0-9]{2,16}\s*(?:到|至|—|-|->))",
            "\n",
            text,
        )
        return [line.strip() for line in with_breaks.splitlines() if line.strip()]

    @classmethod
    def _normalize_site_locations(cls, parsed: dict) -> None:
        for city_key, address_key in (("from_city", "from_address"), ("to_city", "to_address")):
            value = parsed.get(city_key)
            if not isinstance(value, str) or not value.strip():
                continue
            text = cls._strip_site_tail(cls._clean_city(value))
            if not cls._looks_like_site_name(text):
                continue
            parsed[address_key] = parsed.get(address_key) or text
            if text in load_city_words() and not any(token in text for token in ("或", "/", "、")):
                continue
            if any(token in text for token in ("或", "/", "、")) or text in load_site_words():
                parsed.pop(city_key, None)

    @staticmethod
    def _looks_like_site_name(value: str) -> bool:
        text = MessageClassifier._clean_city(value)
        if not text:
            return False
        if text in load_site_words():
            return True
        if any(token in text for token in ("厂", "园区", "货场", "物流园", "基地", "公司")):
            return True
        parts = [part for part in re.split(r"(?:或|/|、|\s+)", text) if part]
        return len(parts) > 1 and all(part in load_site_words() for part in parts)

    @staticmethod
    def _strip_site_tail(value: str) -> str:
        text = MessageClassifier._clean_city(value)
        if not text:
            return text
        stop_words = list(load_goods_words()) + list(load_truck_words()) + [
            "优质",
            "特级",
            "一级",
            "二级",
            "重废",
            "轻废",
            "钢板料",
            "剪料",
            "架管",
            "钢筋段",
        ]
        for word in sorted(stop_words, key=len, reverse=True):
            if word and word in text:
                text = text.split(word, 1)[0]
        text = re.sub(r"\d+(?:\.\d+)?$", "", text)
        text = re.sub(r"(?:装|拉|发)$", "", text)
        return MessageClassifier._clean_city(text)

    @staticmethod
    def _clean_city(value: str) -> str:
        return value.strip("，,。 .、：:;；")

    @staticmethod
    def _format_truck_length(match: re.Match[str]) -> str:
        major = match.group("major")
        minor = match.group("minor") or match.group("decimal")
        if not minor:
            return f"{major}米"
        decimal = minor.rstrip("0") or "0"
        return f"{major}.{decimal}米"

    @classmethod
    def _extract_compact_truck_spec(cls, value: str) -> tuple[str, str] | None:
        truck_types = sorted(
            {word for word in load_truck_words() if not cls._split_compact_truck_word(word)},
            key=len,
            reverse=True,
        )
        type_pattern = "|".join(re.escape(word) for word in truck_types)
        patterns = (
            rf"(?P<length>九米六|九六|四米二|四二|4\.2|6\.8|9\.6|13|17\.5)(?:米)?\s*(?P<type>{type_pattern})",
            rf"(?P<type>{type_pattern})\s*(?P<length>九米六|九六|四米二|四二|4\.2|6\.8|9\.6|13|17\.5)(?:米)?",
            rf"(?P<length>\d{{1,2}})米(?P<minor>\d{{1,2}})\s*(?P<type>{type_pattern})",
        )
        for pattern in patterns:
            match = re.search(pattern, value)
            if not match:
                continue
            length = cls._normalize_compact_truck_length(
                match.group("length"),
                match.groupdict().get("minor"),
            )
            truck_type = match.group("type")
            if length and truck_type:
                return length, truck_type
        return None

    @classmethod
    def _extract_loose_truck_length_alias(cls, value: str) -> str | None:
        for alias in ("九米六", "九六", "四米二", "四二", "十七米五", "十七五"):
            if alias not in value:
                continue
            if alias in {"十七米五", "十七五"}:
                return "17.5米"
            if normalized := cls._normalize_compact_truck_length(alias):
                return normalized
        return None

    @staticmethod
    def _number_looks_like_weight_context(text: str, match: re.Match[str]) -> bool:
        before = text[max(0, match.start() - 4) : match.start()]
        after = text[match.end() : match.end() + 4]
        return bool(
            re.search(r"(?:载重|吨位|重量|重|装|拉)$", before)
            or re.match(r"\s*(?:来|多|几|左右|上下)?\s*(?:吨|顿|炖|方|立方|左右|上下)", after)
        )

    @classmethod
    def _fill_loose_numeric_specs(cls, value: str, parsed: dict[str, Any]) -> None:
        if any(keyword in value for keyword in ("运费", "报价", "价格", "元", "块")):
            return
        text = cls.phone_pattern.sub(" ", value or "")
        text = cls.plate_pattern.sub(" ", text.upper())
        number_matches = list(
            re.finditer(r"(?<![A-Za-z0-9])\d{1,3}(?:\.\d+)?(?![A-Za-z0-9])", text)
        )
        numbers = [match.group(0) for match in number_matches]
        if not parsed.get("truck_length") and (
            alias_length := cls._extract_loose_truck_length_alias(value)
        ):
            parsed["truck_length"] = alias_length
        if not numbers:
            return
        length_aliases = {"4.2", "6.8", "9.6", "13", "17.5"}
        if not parsed.get("truck_length"):
            for match in reversed(number_matches):
                raw = match.group(0)
                if cls._number_looks_like_weight_context(text, match):
                    continue
                if raw in length_aliases:
                    parsed["truck_length"] = cls._normalize_compact_truck_length(raw)
                    break
        if parsed.get("weight_ton"):
            return
        if parsed.get("truck_length") and len(number_matches) >= 2:
            for match in number_matches:
                raw = match.group(0)
                before = text[max(0, match.start() - 1) : match.start()]
                after = text[match.end() : match.end() + 1]
                if "米" in (before + after):
                    continue
                if cls._number_looks_like_weight_context(text, match):
                    continue
                try:
                    weight = float(raw)
                except ValueError:
                    continue
                if 5 <= weight <= 300:
                    parsed["weight_ton"] = weight
                    return
        for match in number_matches:
            raw = match.group(0)
            before = text[max(0, match.start() - 1) : match.start()]
            after = text[match.end() : match.end() + 1]
            if "米" in (before + after):
                continue
            if (
                raw in length_aliases
                and parsed.get("truck_length") == cls._normalize_compact_truck_length(raw)
            ):
                continue
            try:
                weight = float(raw)
            except ValueError:
                continue
            if 5 <= weight <= 300:
                parsed["weight_ton"] = weight
                break

    @classmethod
    def _split_compact_truck_word(cls, value: str) -> tuple[str, str] | None:
        text = str(value or "").strip()
        if not text:
            return None
        match = re.fullmatch(
            r"(?P<length>九米六|九六|四米二|四二|4\.2|6\.8|9\.6|13|17\.5|13米|4米2|6米8|9米6)(?P<type>高栏|平板|冷藏|厢车|箱货|半挂|爬梯|低板|栏板)",
            text,
        )
        if not match:
            return None
        length = cls._normalize_compact_truck_length(match.group("length"))
        truck_type = match.group("type")
        return (length, truck_type) if length else None

    @staticmethod
    def _normalize_compact_truck_length(value: str, minor: str | None = None) -> str | None:
        text = str(value or "").strip()
        aliases = {
            "九米六": "9.6米",
            "九六": "9.6米",
            "四米二": "4.2米",
            "四二": "4.2米",
            "4.2": "4.2米",
            "6.8": "6.8米",
            "9.6": "9.6米",
            "13": "13米",
            "17.5": "17.5米",
            "13米": "13米",
            "4米2": "4.2米",
            "6米8": "6.8米",
            "9米6": "9.6米",
        }
        if minor:
            return f"{text}.{minor.rstrip('0') or '0'}米"
        return aliases.get(text)

    @classmethod
    def _extract_update_city(cls, value: str) -> str | None:
        compact = re.sub(r"\s+", "", value or "")
        patterns = (
            r"(?:变成|变为|改发到|改送到)(?P<city>[\u4e00-\u9fa5]{2,12})",
            r"(?:目的地|卸货地|地址|地方)(?:改|换)(?:成|为|到|去)?(?P<city>[\u4e00-\u9fa5]{2,12})",
            r"(?:改跑|换跑|改走|换走)(?P<city>[\u4e00-\u9fa5]{2,12})",
            r"(?:改|换)(?:成|为|到|去)?(?P<city>[\u4e00-\u9fa5]{2,12})",
            r"(?:还是去|还是到)(?P<city>[\u4e00-\u9fa5]{2,12})",
        )
        for pattern in patterns:
            match = re.search(pattern, compact)
            if not match:
                continue
            city = cls._clean_update_city(match.group("city"))
            if city:
                return city
        return None

    @classmethod
    def _extract_batch_item_reference(cls, value: str) -> int | None:
        compact = re.sub(r"\s+", "", value or "")
        match = re.search(r"(?:第)?(?P<index>\d+|[一二两三四五六七八九十])票", compact)
        if not match:
            return None
        raw_index = match.group("index")
        chinese_digits = {
            "一": 1,
            "二": 2,
            "两": 2,
            "三": 3,
            "四": 4,
            "五": 5,
            "六": 6,
            "七": 7,
            "八": 8,
            "九": 9,
            "十": 10,
        }
        if raw_index.isdigit():
            return int(raw_index)
        return chinese_digits.get(raw_index)

    @classmethod
    def _clean_update_city(cls, value: str) -> str | None:
        city = cls._clean_city(value)
        for stop_word in (
            "今天",
            "明天",
            "后天",
            "装车",
            "装货",
            "卸货",
            "电话",
            "联系",
            "手机",
            "吨位",
            "重量",
            "运费",
            "价格",
            "加钱",
            "差价",
            "可以",
            "行吗",
            "行不",
            "越快",
            "尽快",
            "别去",
            "不要去",
            "不去",
            "不是",
            "别写错",
            "写错",
            "不要",
            "别发",
        ):
            if stop_word in city:
                city = city.split(stop_word, 1)[0]
        city = city.lstrip("到去至").rstrip("了吧啊呀呢哈吗")
        city = cls._normalize_site_name(cls._clean_city(city))
        if cls._destination_change_is_vehicle_spec(city):
            return None
        for known_city in sorted(load_city_words(), key=len, reverse=True):
            if city.startswith(known_city) and city != known_city:
                return known_city
        if not city or cls._is_location_reference(city):
            return None
        return city

    @classmethod
    def _destination_change_is_vehicle_spec(cls, value: str | None) -> bool:
        text = cls._clean_city(str(value or ""))
        if not text:
            return False
        if cls._normalize_compact_truck_length(text) or cls.truck_length_pattern.search(text):
            return True
        return any(word and word in text for word in load_truck_words())

    @classmethod
    def _extract_update_fields(cls, value: str) -> dict[str, Any]:
        parsed: dict[str, Any] = {}
        if weight_match := cls.weight_pattern.search(value):
            parsed["weight_ton"] = float(weight_match.group("value"))
        length_matches = list(cls.truck_length_pattern.finditer(value))
        if length_matches:
            parsed["truck_length"] = cls._format_truck_length(length_matches[-1])
        elif alias_length := cls._extract_loose_truck_length_alias(value):
            parsed["truck_length"] = alias_length
        for word in sorted(load_truck_words(), key=len, reverse=True):
            if word in value:
                if split_word := cls._split_compact_truck_word(word):
                    parsed["truck_length"] = parsed.get("truck_length") or split_word[0]
                    parsed["truck_type"] = split_word[1]
                else:
                    parsed["truck_type"] = word
                break
        if location := cls._extract_current_location_update(value):
            parsed["from_address"] = location
            if city := cls._city_from_address(location):
                parsed["from_city"] = city
        return parsed

    @classmethod
    def _extract_current_location_update(cls, value: str) -> str | None:
        patterns = (
            r"(?:当前位置|现在位置|车的位置|车在|现在在|人在)(?:也)?(?:改|换)?(?:成|为|到|在)?(?P<address>[^，,。、；;\n]+)",
            r"(?:位置|地方)(?:也)?(?:改|换)(?:成|为|到|去)?(?P<address>[^，,。、；;\n]+)",
        )
        for pattern in patterns:
            match = re.search(pattern, value)
            if not match:
                continue
            address = cls._clean_address(match.group("address"))
            address = address.rstrip("了吧啊呀呢哈吗")
            if address and not cls._is_location_reference(address):
                return address
        return None

    @classmethod
    def _clean_explicit_destination(cls, value: str) -> str | None:
        city = cls._clean_update_city(value)
        if not city:
            return None
        if city in IGNORE_WORDS or city.startswith("收到"):
            return None
        if city.endswith(("都行", "都可以", "能跑", "可跑", "货")):
            for suffix in ("都行", "都可以", "能跑", "可跑", "货"):
                if city.endswith(suffix):
                    city = cls._clean_city(city[: -len(suffix)])
        if split := cls._split_area_destination(city):
            return split[0]
        for known_city in sorted(load_city_words(), key=len, reverse=True):
            if city.startswith(known_city):
                return known_city
        return city

    @classmethod
    def _looks_like_update_intent(cls, value: str) -> bool:
        compact = re.sub(r"\s+", "", value or "")
        if cls._extract_update_city(compact):
            return True
        return any(word in compact for word in UPDATE_INTENT_WORDS)

    @staticmethod
    def _looks_like_question_not_rejection(value: str) -> bool:
        compact = re.sub(r"\s+", "", value or "")
        return any(token in compact for token in ("能不能", "可不可以", "行不行"))

    @classmethod
    def _looks_like_driver_available_after_unload(cls, value: str) -> bool:
        if not any(token in value for token in ("刚卸完", "刚卸好", "刚卸了", "卸完在", "卸完了在")):
            return False
        has_vehicle_detail = bool(
            cls.plate_pattern.search(value.upper())
            or cls.truck_length_pattern.search(value)
            or any(word in value for word in load_truck_words())
        )
        has_availability_hint = any(
            token in value
            for token in (
                "空车",
                "空着",
                "车在",
                "找货",
                "顺路",
                "回程",
                "返程",
                "全国",
                "可去",
                "能去",
                "想去",
                "能跑",
                "都能跑",
                "可跑",
                "可装",
                "能走",
                "方向",
                "载重",
                "吨以内",
            )
        ) or ("有车" in value and "刚卸" in value)
        return has_vehicle_detail and has_availability_hint

    @staticmethod
    def _looks_like_non_business_chat(value: str) -> bool:
        compact = re.sub(r"\s+", "", value or "")
        compact_plain = re.sub(r"[，。！？、,.!?；;：:（）()【】\[\]{}<>《》\"'“”‘’/\\\-]+", "", compact)
        if compact_plain in {"收到收到", "收到我看看定位", "收到收到我看看定位", "我看看定位"}:
            return True
        if compact_plain.startswith("收到") and len(compact_plain) <= 12 and not any(
            hint in compact_plain for hint in ("货", "车", "吨", "米", "去")
        ):
            return True
        if any(pattern in value for pattern in NON_BUSINESS_PATTERNS):
            return True
        if value.endswith("吗") and any(word in value for word in ("什么", "意思", "有吗", "划算")):
            return True
        return False

    @classmethod
    def _extract_destination_update(cls, value: str) -> str | None:
        match = re.search(
            r"(?:卸货到|卸到|送到|目的地|卸货地)[:：\s]*(?P<city>[\u4e00-\u9fa5]{2,8})",
            value,
        )
        if not match:
            return None
        city = cls._clean_update_city(match.group("city"))
        if cls._is_location_reference(city):
            return None
        return city or None

    @classmethod
    def _extract_explicit_destination(cls, value: str) -> str | None:
        patterns = (
            r"(?:先奔|奔|发往|送到|卸到|去|到|跑|找)(?P<city>[\u4e00-\u9fa5]{2,12})",
            r"(?:想去|可去|能跑|可跑)(?P<city>[\u4e00-\u9fa5]{2,12})",
        )
        for pattern in patterns:
            for match in re.finditer(pattern, value):
                start = max(0, match.start() - 4)
                prefix = value[start : match.start()]
                if any(token in prefix for token in ("不", "别", "不要", "先别")):
                    continue
                city = cls._clean_explicit_destination(match.group("city"))
                if city and not cls._is_location_reference(city):
                    return city
        return None

    @classmethod
    def _extract_destination_with_area(cls, value: str) -> tuple[str, str] | None:
        patterns = (
            r"(?:找|去|到|跑|想去|可去|能跑|可跑)?(?P<destination>[\u4e00-\u9fa5]{2,16}?)(?P<area>那片|下面县里|附近园区|哪个园区|周边|附近|周围)(?:方向都中|方向|货|能跑|可跑|都行|都可以)?",
        )
        for pattern in patterns:
            for match in re.finditer(pattern, value or ""):
                raw_destination = match.group("destination") or ""
                if re.search(
                    r"(?:货在|车在|当前位置|现在在|人在|空着在|刚卸完在|卸完在|刚卸好在|卸好了在)",
                    raw_destination,
                ):
                    continue
                start = max(0, match.start() - 4)
                if any(token in (value or "")[start : match.start()] for token in ("不", "别", "不要", "先别")):
                    continue
                after = (value or "")[match.end() : match.end() + 10]
                if any(token in after for token in ("有一票", "有货", "需要车", "需要拉", "装车", "发货")):
                    continue
                destination = cls._clean_city(raw_destination + match.group("area"))
                split = cls._split_area_destination(destination)
                if split:
                    city, address = split
                    return city, address
                city = cls._clean_explicit_destination(raw_destination)
                area = cls._clean_city(match.group("area"))
                if city and area and not cls._is_location_reference(city):
                    return city, f"{city}{area}"
        return None

    @classmethod
    def _extract_fuzzy_region_destination(cls, value: str) -> str | None:
        region_pattern = "|".join(re.escape(region) for region in sorted(FUZZY_REGION_DESTINATIONS, key=len, reverse=True))
        patterns = (
            rf"(?:往|去|到|跑|发往|卸到|卸|找)(?P<region>{region_pattern})(?:方向|都能卸|都可卸|都行|都可以|能跑|可跑)?",
            rf"(?P<region>{region_pattern})(?:方向|都能卸|都可卸|都行|都可以|能跑|可跑)",
        )
        for pattern in patterns:
            match = re.search(pattern, value or "")
            if match:
                return cls._clean_city(match.group("region"))
        return None

    @classmethod
    def _split_area_destination(cls, value: str | None) -> tuple[str, str] | None:
        text = cls._clean_city(str(value or ""))
        if not text:
            return None
        text = re.sub(r"(?:方向都中|方向|都行|都可以|能跑|可跑|货)$", "", text)
        if not re.search(r"(?:那片|下面县里|附近园区|哪个园区|周边|附近|周围)", text):
            return None
        for known_city in sorted(load_city_words(), key=len, reverse=True):
            if re.search(r"(?:那片|下面县|附近园区|哪个园区|周边|附近|周围|都行|方向)", known_city):
                continue
            normalized_city = known_city.replace("省", "").replace("市", "")
            if text.startswith(known_city) or (
                normalized_city and text.startswith(normalized_city)
            ):
                return known_city, text
        return None

    @staticmethod
    def _looks_like_destination_update(value: str, parsed: dict) -> bool:
        if not parsed.get("to_city"):
            return False
        if parsed.get("from_city") or parsed.get("goods_name") or parsed.get("weight_ton"):
            return False
        return any(word in value for word in ("卸货到", "卸到", "送到", "目的地", "卸货地"))

    @classmethod
    def _looks_like_false_route(
        cls,
        from_city: str,
        to_city: str,
        separator: str,
        value: str,
        route_match: re.Match[str] | None = None,
    ) -> bool:
        if cls._is_location_reference(from_city) or cls._is_location_reference(to_city):
            return True
        if route_match:
            prefix = value[max(0, route_match.start() - 6) : route_match.start()]
            matched_text = route_match.group(0)
            context = f"{prefix}{matched_text}"
            if any(token in context for token in ("别去", "不要去", "先别去", "不去", "别发往", "不发往")):
                return True
            if "不是" in prefix:
                return True
        noisy_from_tokens = ("车", "司机", "货", "这个", "那个", "还是", "上次", "之前")
        noisy_to_tokens = ("向地址", "地址", "哪里", "哪儿")
        truck_tokens = load_truck_words()
        goods_tokens = load_goods_words()
        if (
            from_city.endswith("米")
            or any(token in from_city for token in noisy_from_tokens)
            or re.search(r"(?:吨|顿|炖|方|以内|左右|上下|载重)", from_city) is not None
            or any(token in from_city for token in truck_tokens)
            or any(token in from_city for token in goods_tokens)
        ):
            return True
        if separator != "去":
            return False
        return any(token in to_city for token in noisy_to_tokens)

    @classmethod
    def _drop_location_references(cls, parsed: dict) -> None:
        for key in ("from_city", "to_city", "from_address", "to_address"):
            value = parsed.get(key)
            if isinstance(value, str) and cls._is_location_reference(value):
                parsed.pop(key, None)

    @classmethod
    def _normalize_fuzzy_region_destination(cls, parsed: dict) -> None:
        to_city = cls._clean_city(str(parsed.get("to_city") or ""))
        if not to_city:
            return
        if to_city in FUZZY_REGION_DESTINATIONS or any(
            token in to_city for token in ("都行", "都可以")
        ):
            parsed["to_address"] = parsed.get("to_address") or to_city
            parsed.pop("to_city", None)

    @classmethod
    def _drop_origin_leaked_destination_address(cls, parsed: dict) -> None:
        to_city = cls._clean_city(str(parsed.get("to_city") or ""))
        to_address = cls._clean_address(str(parsed.get("to_address") or ""))
        if not to_city or not to_address or to_city in to_address:
            return
        origin_values = [
            cls._clean_address(str(parsed.get("from_address") or "")),
            cls._clean_city(str(parsed.get("from_city") or "")),
        ]
        for origin in origin_values:
            if not origin or cls._same_city(origin, to_city):
                continue
            if (
                to_address == origin
                or to_address.startswith(origin)
                or origin.startswith(to_address)
            ):
                parsed.pop("to_address", None)
                return

    @staticmethod
    def _is_location_reference(value: str | None) -> bool:
        text = MessageClassifier._clean_city(str(value or ""))
        if not text:
            return False
        if text in LOCATION_REFERENCE_VALUES:
            return True
        return any(token in text for token in ("老地方", "原装货", "原地址", "不变"))

    @staticmethod
    def _extract_labeled_address(value: str, pattern: re.Pattern[str]) -> str | None:
        match = pattern.search(value)
        if not match:
            return None
        address = MessageClassifier._clean_address(match.group("address"))
        if not address or address in {"有车", "空车", "找货"}:
            return None
        return address

    @staticmethod
    def _clean_address(value: str) -> str:
        text = MessageClassifier._clean_city(value)
        text = MessageClassifier._normalize_site_name(text)
        text = re.sub(
            r"^(?:哥|老板|姐|师傅|麻烦看下|刚忙完才回|别嫌我啰嗦哈|我这边问好了|先记一下|这条别漏|不是广告哈)[，,。、；;\s]*",
            "",
            text,
        )
        if marker := re.search(
            r"(?:^|[，,。、；;\s\n])(?:货在|车在|当前位置|现在在|人在|空着在|刚卸完在|卸完在|刚卸好在|卸好了在)(?P<address>.+)",
            text,
        ):
            text = marker.group("address")
        text = re.sub(r"^(?:货在|车在|当前位置|现在在|人在|空着在|刚卸完在|卸完在|刚卸好在|卸好了在)+", "", text)
        text = re.sub(r"(?:这边有车|有车|空车|找货)$", "", text)
        text = re.split(r"(?:有一票|有\d|有\s*\d|需要拉|需要车|叫车|找车|发货|装车|拉货|搬家|有货|去|发往|送到|卸到)", text, maxsplit=1)[0]
        stop_patterns = [
            r"\s*(?:，|,|。|、|；|;|\n).*$",
            r"\s*\d+(?:\.\d+)?\s*(?:来|多|几|左右|上下)?\s*(?:吨|顿|炖|方|立方|m3|M3|cbm|CBM).*$",
            r"\s+\d{1,2}(?:\.\d)?\s*(?:米|m|M)",
            r"\s+(?:高栏|平板|冷藏|厢车|半挂|爬梯|低板|栏板)",
            r"\s+(?:去向地址|目的地址|目的地详细|卸货地址|卸货点)",
            r"\s+(?:今天|明天|后天|随时|随时发车|随时可走|随时能走)",
            r"\s+(?:周边|附近|周围)(?:县市|城市|地区)?(?:随时)?(?:可以|可去|可跑|都行|都可以)?",
            r"\s+全国(?:可去|都可去|都能去|可跑|都可跑|都能跑)",
            r"\s+1[3-9]\d{9}",
            r"\s+[\u4e00-\u9fa5][A-Z][A-Z0-9]{5,6}",
        ]
        for pattern in stop_patterns:
            if stop := re.search(pattern, text):
                text = text[: stop.start()]
        text = MessageClassifier._normalize_site_name(MessageClassifier._clean_city(text))
        if MessageClassifier._multi_site_candidate(text) and re.search(r"(?:那边|这边)$", text):
            text = re.sub(r"(?:那边|这边)$", "", text)
        text = MessageClassifier._dedupe_repeated_location_tail(text)
        return MessageClassifier._compact_address_candidate(text)

    @classmethod
    def _clean_route_endpoint(cls, value: str) -> str:
        text = cls._clean_city(value)
        text = re.sub(r"(?:发一票|发货|发车|装货|卸货|卸)$", "", text)
        for city in sorted(load_city_words(), key=len, reverse=True):
            if text == city:
                return text
            if text.startswith(city) and re.fullmatch(rf"{re.escape(city)}(?:发一票|发货|发车|装货|卸货|卸)?", text):
                return city
            if text.endswith(city) and re.fullmatch(rf"(?:发一票|发货|发车|装货|卸货|卸)?{re.escape(city)}", text):
                return city
        return text

    @staticmethod
    def _compact_address_candidate(value: str) -> str:
        text = MessageClassifier._clean_city(value)
        if not text:
            return text
        if len(text) <= 24:
            return text
        if any(separator in text for separator in ("或", "/", "、")) and any(
            site in text for site in load_site_words()
        ):
            return text
        for site in sorted(load_site_words(), key=len, reverse=True):
            if site in text:
                start = max(0, text.rfind(" ", 0, text.index(site)) + 1)
                return MessageClassifier._clean_city(text[start:])
        for city in sorted(load_city_words(), key=len, reverse=True):
            if city in text:
                start = text.index(city)
                tail = text[start:]
                tail = re.split(r"(?:\s|，|,|。|；|;|\n)", tail, maxsplit=1)[0]
                if tail != city and tail.startswith(city) and re.search(
                    r"(?:东|西|南|北|边|门口|场子|院|厂|园区|冷库|货场|物流园|附近|高速口|路口|收费站)",
                    tail[len(city) :],
                ):
                    return MessageClassifier._clean_city(tail)
                return MessageClassifier._clean_city(tail)
        return MessageClassifier._clean_city(text[-24:])

    @staticmethod
    def _dedupe_repeated_location_tail(value: str) -> str:
        text = MessageClassifier._clean_city(value)
        if not text:
            return text
        for token in ("那个场子", "这个场子", "场子", "那个院", "厂门口", "门口", "附近"):
            repeated = f"{token}{token}"
            while repeated in text:
                text = text.replace(repeated, token)
        return text

    @staticmethod
    def _has_cargo_action_hint(value: str) -> bool:
        return any(hint in value for hint in CARGO_ACTION_HINTS)

    @staticmethod
    def _has_driver_availability_hint(value: str) -> bool:
        compact = re.sub(r"\s+", "", value or "")
        weak_driver_words = {"司机"}
        if any(word in compact for word in weak_driver_words) and not any(
            hint in compact
            for hint in (
                "有车",
                "空车",
                "空着",
                "找货",
                "顺路",
                "回程",
                "返程",
                "车在",
                "可装",
                "可走",
                "能跑",
                "刚卸完",
                "刚卸好",
                "卸完在",
            )
        ):
            return False
        return any(
            hint in value
            for hint in (
                "有车",
                "空车",
                "空着",
                "找货",
                "顺路",
                "回程",
                "返程",
                "车在",
                "可装",
                "可走",
                "可跑",
                "能跑",
                "刚卸完",
                "刚卸好",
                "卸完在",
            )
        )

    def _fill_loose_cargo_fields(self, value: str, parsed: dict) -> None:
        if not parsed.get("from_address") and (
            address := self._extract_loose_from_address(value)
        ):
            parsed["from_address"] = address
            if not parsed.get("from_city"):
                parsed["from_city"] = self._city_from_address(address)
            if parsed.get("from_city") and self._same_city(
                parsed.get("to_city"), parsed["from_city"]
            ):
                parsed.pop("to_city", None)
            return
        if not parsed.get("from_city"):
            cities = self._extract_city_words(value)
            if cities:
                parsed["from_city"] = cities[0]
        if parsed.get("from_address"):
            return

    def _extract_loose_from_address(self, value: str) -> str | None:
        text = self.phone_pattern.sub("", value)
        stop_patterns = [
            r"(?:\s|[，,。、；;\n])需要(?:\s|$)",
            r"(?:\s|[，,。、；;\n])?(?:需要拉|需要车|叫车|找车|发货|装车|拉货|搬家|有货)",
            r"(?:\s|[，,。、；;\n])?有\s*\d+(?:\.\d+)?\s*(?:来|多|几|左右|上下)?\s*(?:吨|顿|炖|方|立方|m3|M3|cbm|CBM)",
            r"\d+(?:\.\d+)?\s*(?:来|多|几|左右|上下)?\s*(?:吨|顿|炖|方|立方|m3|M3|cbm|CBM)",
            r"(?:\s|[，,。、；;\n])(?:联系电话|电话|手机|联系)",
        ]
        end = len(text)
        for pattern in stop_patterns:
            if stop := re.search(pattern, text):
                end = min(end, stop.start())
        candidate = self._strip_contact_name(text[:end])
        candidate = self._clean_address(candidate)
        if not candidate or len(candidate) < 2:
            return None
        if re.search(r"[\u4e00-\u9fa5A-Za-z0-9]{2,20}\s*(?:到|至|发往|->|—+|－+|-+)\s*[\u4e00-\u9fa5A-Za-z0-9]{2,20}", candidate):
            return None
        has_known_site = any(site and site in candidate for site in load_site_words())
        if not any(city in candidate for city in load_city_words()) and not has_known_site:
            return None
        return candidate

    @staticmethod
    def _strip_contact_name(value: str) -> str:
        parts = [part for part in re.split(r"\s+", value.strip()) if part]
        if len(parts) >= 2 and re.fullmatch(r"[\u4e00-\u9fa5]{2,4}", parts[-1]):
            suffixes = ("先生", "女士", "师傅", "老板", "经理")
            if parts[-1].endswith(suffixes) or len(parts[-1]) <= 3:
                return " ".join(parts[:-1])
        return value

    def _extract_goods_name(self, value: str) -> str | None:
        if "搬家" in value:
            return "搬家"
        match = self.weight_pattern.search(value)
        if not match:
            return None
        tail = value[match.end() :]
        tail = self.phone_pattern.sub("", tail)
        tail = re.sub(r"(?:今天|明天|后天|装车|发货|联系电话|电话|手机|联系)", " ", tail)
        tail = re.split(r"(?:需要拉|需要车|叫车|找车|拉货|有货|，|,|。|；|;)", tail, maxsplit=1)[0]
        tail = self._strip_contact_name(tail)
        tail = self._clean_city(tail)
        tail = re.sub(r"\s+", "", tail)
        if 1 <= len(tail) <= 12 and re.fullmatch(r"[\u4e00-\u9fa5A-Za-z0-9]+", tail):
            return tail
        return None

    @staticmethod
    def _extract_city_words(value: str) -> list[str]:
        found = []
        for city in sorted(load_city_words(), key=len, reverse=True):
            if city in value:
                found.append((value.index(city), city))
        return [city for _, city in sorted(found)]

    @staticmethod
    def _normalize_site_name(value: str) -> str:
        text = MessageClassifier._clean_city(value)
        if not text:
            return text
        suffixes = ("厂区", "园区", "钢厂", "货场", "物流园", "物流园区", "厂", "基地", "公司", "工厂")
        if any(text.endswith(suffix) or suffix in text for suffix in suffixes):
            return text
        return text

    @staticmethod
    def _city_from_address(value: str | None) -> str | None:
        address = MessageClassifier._clean_city(value or "")
        if not address:
            return None
        city_words = load_city_words()
        normalized_address = address.replace("省", "").replace("市", "")
        for city in sorted(city_words, key=len, reverse=True):
            normalized_city = city.replace("省", "").replace("市", "")
            if (
                address == city
                or address.startswith(city)
                or normalized_address == normalized_city
                or normalized_address.startswith(normalized_city)
            ):
                return MessageClassifier._canonical_city_name(city, city_words)
        for city in sorted(city_words, key=len, reverse=True):
            normalized_city = city.replace("省", "").replace("市", "")
            if city in address or normalized_city in normalized_address:
                return MessageClassifier._canonical_city_name(city, city_words)
        return None

    @staticmethod
    def _canonical_city_name(city: str, city_words: set[str]) -> str:
        normalized_city = city.replace("省", "").replace("市", "")
        if normalized_city in city_words:
            return normalized_city
        return city

    @staticmethod
    def _same_city(left: str | None, right: str | None) -> bool:
        if not left or not right:
            return False
        return left.replace("省", "").replace("市", "") == right.replace("省", "").replace("市", "")

    @staticmethod
    def _multi_site_candidate(value: str | None) -> bool:
        return bool(value and any(token in value for token in ("或", "/", "、")))

@lru_cache(maxsize=1)
def load_city_words() -> set[str]:
    words = _load_words(CITY_WORDS_PATH, DEFAULT_CITY_WORDS)
    return {word for word in words if _looks_like_valid_city_dictionary_word(word)} | DEFAULT_CITY_WORDS


@lru_cache(maxsize=1)
def load_truck_words() -> set[str]:
    words = _load_words(TRUCK_WORDS_PATH, DEFAULT_TRUCK_WORDS)
    return {word for word in words if _looks_like_valid_truck_dictionary_word(word)} | DEFAULT_TRUCK_WORDS


@lru_cache(maxsize=1)
def load_goods_words() -> set[str]:
    return _load_words(GOODS_WORDS_PATH, DEFAULT_GOODS_WORDS)


@lru_cache(maxsize=1)
def load_site_words() -> set[str]:
    words = _load_words(SITE_WORDS_PATH, DEFAULT_SITE_WORDS)
    return {word for word in words if _looks_like_valid_site_dictionary_word(word)} | DEFAULT_SITE_WORDS


def _load_words(path: Path, defaults: set[str]) -> set[str]:
    if path.exists():
        words = {
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        if words:
            return words
    return defaults


def _looks_like_valid_city_dictionary_word(value: str) -> bool:
    text = (value or "").strip()
    if not text:
        return False
    if text in DEFAULT_CITY_WORDS:
        return True
    if re.search(r"\d", text) or any(token in text for token in ("到", "吨", "车", "刚卸", "这边有车", "哪个园区", "下面县", "那片", "都行", "方向")):
        return False
    if re.match(r"^(?:发|卸|装|去|找|跑|往)", text):
        return False
    if any(token in text for token in ("附近", "周边", "周围", "或", "/", "、")):
        return False
    if re.search(r"(?:厂|园区|货场|物流园|基地|公司|工厂|门口|场子|院|冷库)", text):
        return False
    for base in sorted(DEFAULT_CITY_WORDS | DEFAULT_SITE_WORDS, key=len, reverse=True):
        if text != base and text.startswith(base) and _has_directional_or_site_tail(text, base):
            return False
    return bool(re.fullmatch(r"[\u4e00-\u9fa5]{2,8}", text))


def _looks_like_valid_truck_dictionary_word(value: str) -> bool:
    text = (value or "").strip()
    if not text:
        return False
    if text in DEFAULT_TRUCK_WORDS:
        return True
    if re.fullmatch(r"(?:九六|九米六|4\.2|6\.8|9\.6|13|17\.5|4米2|6米8|9米6|13米|17米5)?(?:高栏|平板|冷藏|厢车|箱货|半挂|爬梯|低板|栏板|罐车|飞翼车|小面|微面|小面包|面包车)", text):
        return True
    if re.search(r"(?:电话|地址|补|刚卸|这边有车|园区|场子|门口|附近|周边|[A-Z]\d)", text):
        return False
    return bool(re.fullmatch(r"[\u4e00-\u9fa5A-Za-z0-9.米]{2,12}", text))


def _looks_like_valid_site_dictionary_word(value: str) -> bool:
    text = (value or "").strip()
    if not text:
        return False
    if text in DEFAULT_SITE_WORDS:
        return True
    if MessageClassifier.plate_pattern.fullmatch(text) or re.fullmatch(r"\d+(?:\.\d+)?", text):
        return False
    if any(token in text for token in ("刚卸完", "这边有车", "不是广告", "晚点补", "地址晚点补", "找", "想", "催")):
        return False
    if _looks_like_valid_truck_dictionary_word(text) and not re.search(r"(?:厂|园区|货场|物流园|基地|公司|工厂|门口|场子|院|冷库|附近)", text):
        return False
    return bool(re.fullmatch(r"[\u4e00-\u9fa5A-Za-z0-9/、或.\-]{2,30}", text))


def _has_directional_or_site_tail(value: str, base: str) -> bool:
    if not value.startswith(base) or value == base:
        return False
    tail = value[len(base) :]
    return bool(tail and re.search(r"(?:东|西|南|北|边|门口|场子|院|厂|园区|冷库|货场|物流园|附近|高速口|路口|收费站)", tail))
