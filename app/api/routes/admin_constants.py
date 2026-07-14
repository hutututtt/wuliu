from pathlib import Path

from app.services.message_classifier import (
    CITY_WORDS_PATH,
    DEFAULT_CITY_WORDS,
    DEFAULT_GOODS_WORDS,
    DEFAULT_TRUCK_WORDS,
    GOODS_WORDS_PATH,
    TRUCK_WORDS_PATH,
    load_city_words,
    load_goods_words,
    load_truck_words,
)

ALLOWED_AVATAR_HOST_SUFFIXES = ("qlogo.cn", "wework.qpic.cn", "wx.qlogo.cn")
REAL_MESSAGE_FILTER_DATASET_PATH = Path("data/real_message_filter_train.jsonl")
MATCH_ACTION_PRIORITIES = {
    "fill_geo": (100, "先补坐标，避免错误推荐"),
    "manual_review": (90, "风险客户先人工复核"),
    "notice_failed": (88, "通知发送失败需优先处理"),
    "notice_blocked": (86, "一侧已触达时优先补齐另一侧通知条件"),
    "confirm_time": (82, "装车或到场时间先确认"),
    "complete_info": (78, "业务资料未收齐先补资料"),
    "notify_now": (70, "高分可信匹配优先通知"),
    "send_notice": (68, "通知草稿待发送"),
    "complete_trip": (65, "已确认匹配推进成交"),
    "wait_reply": (40, "通知后等待客户反馈"),
    "candidate": (30, "候选匹配低优先级观察"),
    "done": (10, "已完成匹配仅作复盘"),
    "closed": (0, "已关闭匹配不再推进"),
}
ATTACHMENT_MESSAGE_TYPES = ("image", "voice", "video", "file")
ACTIVE_CARGO_STATUSES = ("new", "collecting", "pending_match", "matched")
ACTIVE_MATCH_STATUSES = ("recommended", "confirmed")

DICTIONARIES = {
    "cities": {
        "label": "城市词库",
        "path": CITY_WORDS_PATH,
        "defaults": DEFAULT_CITY_WORDS,
        "cache_clear": load_city_words.cache_clear,
    },
    "trucks": {
        "label": "车型词库",
        "path": TRUCK_WORDS_PATH,
        "defaults": DEFAULT_TRUCK_WORDS,
        "cache_clear": load_truck_words.cache_clear,
    },
    "goods": {
        "label": "货物词库",
        "path": GOODS_WORDS_PATH,
        "defaults": DEFAULT_GOODS_WORDS,
        "cache_clear": load_goods_words.cache_clear,
    },
}
