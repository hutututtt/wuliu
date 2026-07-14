import json
import math
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_MODEL_PATH = Path("data/message_filter_model.json")
DEFAULT_FASTTEXT_MODEL_PATH = Path("data/message_filter_fasttext.bin")
DEFAULT_DATASET_PATH = Path("data/simulated_message_filter_train.jsonl")
DEFAULT_REPORT_PATH = Path("data/message_filter_training_report.json")
LABEL_BUSINESS = "business"
LABEL_OTHER = "other"

CITIES = {
    "华北": [
        "北京",
        "天津",
        "石家庄",
        "唐山",
        "邯郸",
        "保定",
        "太原",
        "大同",
        "临汾",
        "侯马",
        "翼城",
    ],
    "东北": ["沈阳", "大连", "鞍山", "长春", "哈尔滨", "大庆", "鸡西"],
    "华东": [
        "上海",
        "南京",
        "无锡",
        "徐州",
        "苏州",
        "杭州",
        "宁波",
        "合肥",
        "济南",
        "青岛",
        "济宁",
    ],
    "华南": ["广州", "深圳", "佛山", "东莞", "南宁", "柳州", "海口"],
    "华中": ["郑州", "洛阳", "武汉", "宜昌", "长沙"],
    "西南": ["重庆", "成都", "贵阳", "昆明", "大理"],
    "西北": ["西安", "兰州", "西宁", "银川", "乌鲁木齐", "哈密"],
}
ALL_CITIES = [city for cities in CITIES.values() for city in cities]
GOODS = [
    "煤炭",
    "焦炭",
    "钢卷",
    "钢材",
    "水泥",
    "砂石",
    "铁精粉",
    "玉米",
    "小麦",
    "水果",
    "蔬菜",
    "设备",
    "机械",
    "百货",
    "普货",
]
TRUCK_TYPES = ["高栏", "平板", "冷藏", "厢车", "箱货", "半挂", "低板"]
TRUCK_LENGTHS = ["3.5m", "4.2米", "6.8米", "9.6米", "13米", "17.5米"]
JUNK_TEMPLATES = [
    "你好",
    "在吗",
    "好的",
    "收到",
    "谢谢",
    "哈哈",
    "今天天气真好",
    "吃饭了吗",
    "早安",
    "晚安",
    "加微信看货",
    "扫码加好友",
    "点击链接",
    "代办发票",
    "贷款找我",
    "广告推广",
    "招聘司机",
    "嗯嗯",
    "知道了",
    "稍后联系",
]


SEED_TRAINING_SAMPLES: list[tuple[str, str]] = [
    ("临汾到郑州 10吨钢卷 明天装车", LABEL_BUSINESS),
    ("渭南 3.5m箱货 随时发车 全国可去", LABEL_BUSINESS),
    ("运城到西安 8吨普货 今天装", LABEL_BUSINESS),
    ("侯马 9米6高栏 明天太原", LABEL_BUSINESS),
    ("车在侯马北高速口 去郑州", LABEL_BUSINESS),
    ("山东济宁到江苏南京煤炭60吨", LABEL_BUSINESS),
    ("广东广州发广西柳州水泥20吨", LABEL_BUSINESS),
    ("新疆乌鲁木齐至兰州焦炭40T", LABEL_BUSINESS),
    ("成都到重庆 30吨普货", LABEL_BUSINESS),
    ("13米平板 空车 找货", LABEL_BUSINESS),
    ("9.6米高栏 回程车", LABEL_BUSINESS),
    ("改天津 货还走", LABEL_BUSINESS),
    ("这票货不发了", LABEL_BUSINESS),
    ("车坏了去不了了", LABEL_BUSINESS),
    ("已送达签收", LABEL_BUSINESS),
    ("明天装车 30吨煤", LABEL_BUSINESS),
    ("你好", LABEL_OTHER),
    ("在吗", LABEL_OTHER),
    ("收到", LABEL_OTHER),
    ("好的谢谢", LABEL_OTHER),
    ("哈哈", LABEL_OTHER),
    ("今天天气真好", LABEL_OTHER),
    ("晚上吃什么", LABEL_OTHER),
    ("加微信看货", LABEL_OTHER),
    ("朋友圈点赞", LABEL_OTHER),
    ("会议几点开始", LABEL_OTHER),
    ("发个红包", LABEL_OTHER),
    ("这个软件怎么用", LABEL_OTHER),
    ("图片收到了", LABEL_OTHER),
    ("没事了", LABEL_OTHER),
    ("稍后联系", LABEL_OTHER),
]


@dataclass(frozen=True)
class LocalFilterPrediction:
    is_business: bool
    confidence: float
    positive_score: float
    negative_score: float
    model_version: str
    strategy: str = "naive_bayes"
    fasttext_label: str | None = None
    fasttext_confidence: float | None = None


class LocalMessageFilter:
    def __init__(self, model: dict[str, Any]) -> None:
        self.model = model
        self.labels = [LABEL_BUSINESS, LABEL_OTHER]
        self.vocab = set(model.get("vocab") or [])
        self.alpha = float(model.get("alpha") or 1.0)
        self.threshold = float(model.get("threshold") or 0.65)
        self.class_counts = {
            label: int((model.get("class_counts") or {}).get(label) or 0)
            for label in self.labels
        }
        self.feature_counts = {
            label: Counter((model.get("feature_counts") or {}).get(label) or {})
            for label in self.labels
        }
        self.feature_totals = {
            label: int((model.get("feature_totals") or {}).get(label) or 0)
            for label in self.labels
        }

    @classmethod
    def train(
        cls,
        samples: list[tuple[str, str]],
        *,
        threshold: float = 0.65,
        alpha: float = 1.0,
    ) -> "LocalMessageFilter":
        class_counts: Counter[str] = Counter()
        feature_counts: dict[str, Counter[str]] = defaultdict(Counter)
        vocab: set[str] = set()
        for text, label in samples:
            if label not in {LABEL_BUSINESS, LABEL_OTHER}:
                continue
            features = _features(text)
            if not features:
                continue
            class_counts[label] += 1
            feature_counts[label].update(features)
            vocab.update(features)

        model = {
            "version": "local-naive-bayes-v1",
            "threshold": threshold,
            "alpha": alpha,
            "labels": [LABEL_BUSINESS, LABEL_OTHER],
            "class_counts": dict(class_counts),
            "feature_counts": {
                label: dict(feature_counts[label]) for label in [LABEL_BUSINESS, LABEL_OTHER]
            },
            "feature_totals": {
                label: sum(feature_counts[label].values())
                for label in [LABEL_BUSINESS, LABEL_OTHER]
            },
            "vocab": sorted(vocab),
        }
        return cls(model)

    @classmethod
    def load(cls, path: Path = DEFAULT_MODEL_PATH) -> "LocalMessageFilter":
        payload = json.loads(path.read_text(encoding="utf-8"))
        return cls(payload)

    def save(self, path: Path = DEFAULT_MODEL_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.model, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )

    def predict(self, text: str | None) -> LocalFilterPrediction:
        features = _features(text or "")
        if not features:
            return LocalFilterPrediction(
                is_business=False,
                confidence=0.0,
                positive_score=float("-inf"),
                negative_score=0.0,
                model_version=str(self.model.get("version") or "unknown"),
            )
        positive_score = self._score(LABEL_BUSINESS, features)
        negative_score = self._score(LABEL_OTHER, features)
        confidence = _sigmoid(positive_score - negative_score)
        return LocalFilterPrediction(
            is_business=confidence >= self.threshold,
            confidence=round(confidence, 4),
            positive_score=round(positive_score, 4),
            negative_score=round(negative_score, 4),
            model_version=str(self.model.get("version") or "unknown"),
        )

    def _score(self, label: str, features: Counter[str]) -> float:
        total_docs = sum(self.class_counts.values())
        class_count = self.class_counts.get(label, 0)
        label_count = len(self.labels)
        score = math.log((class_count + self.alpha) / (total_docs + self.alpha * label_count))
        vocab_size = max(len(self.vocab), 1)
        total_features = self.feature_totals.get(label, 0)
        denominator = total_features + self.alpha * vocab_size
        counts = self.feature_counts.get(label, Counter())
        for feature, count in features.items():
            feature_count = counts.get(feature, 0)
            score += count * math.log((feature_count + self.alpha) / denominator)
        return score


class HybridMessageFilter:
    def __init__(
        self,
        naive_bayes: LocalMessageFilter,
        *,
        fasttext_model_path: Path = DEFAULT_FASTTEXT_MODEL_PATH,
        fasttext_invalid_confidence: float = 0.7,
        fasttext_valid_confidence: float = 0.7,
        fasttext_review_confidence: float = 0.7,
        naive_bayes_review_confidence: float = 0.65,
    ) -> None:
        self.naive_bayes = naive_bayes
        self.fasttext_model_path = fasttext_model_path
        self.fasttext_invalid_confidence = fasttext_invalid_confidence
        self.fasttext_valid_confidence = fasttext_valid_confidence
        self.fasttext_review_confidence = fasttext_review_confidence
        self.naive_bayes_review_confidence = naive_bayes_review_confidence
        self._fasttext_model: Any | None = None
        self._fasttext_load_error: str | None = None

    def predict(self, text: str | None) -> LocalFilterPrediction:
        fasttext_result = self._predict_fasttext(text or "")
        nb_prediction = self.naive_bayes.predict(text)
        if fasttext_result is None:
            return LocalFilterPrediction(
                is_business=nb_prediction.is_business,
                confidence=nb_prediction.confidence,
                positive_score=nb_prediction.positive_score,
                negative_score=nb_prediction.negative_score,
                model_version=nb_prediction.model_version,
                strategy="naive_bayes_fallback",
            )

        ft_label, ft_confidence = fasttext_result
        if ft_label == LABEL_OTHER and ft_confidence >= self.fasttext_invalid_confidence:
            return _hybrid_prediction(
                False,
                ft_confidence,
                nb_prediction,
                ft_label,
                "fasttext_drop",
            )

        is_business = (
            ft_label == LABEL_BUSINESS
            and ft_confidence >= self.fasttext_review_confidence
            and nb_prediction.is_business
            and nb_prediction.confidence >= self.naive_bayes_review_confidence
        )
        confidence = round((ft_confidence + nb_prediction.confidence) / 2, 4)
        return _hybrid_prediction(
            is_business,
            confidence,
            nb_prediction,
            ft_label,
            "fasttext_nb_verified" if is_business else "naive_bayes_drop",
            ft_confidence,
        )

    def _predict_fasttext(self, text: str) -> tuple[str, float] | None:
        model = self._load_fasttext_model()
        if model is None:
            return None
        labels, probabilities = model.predict(_clean_fasttext_text(text), k=1)
        if not labels or not probabilities:
            return None
        label = str(labels[0]).replace("__label__", "")
        mapped = LABEL_BUSINESS if label in {"1", LABEL_BUSINESS} else LABEL_OTHER
        return mapped, float(probabilities[0])

    def _load_fasttext_model(self) -> Any | None:
        if self._fasttext_model is not None:
            return self._fasttext_model
        if self._fasttext_load_error:
            return None
        if not self.fasttext_model_path.exists():
            self._fasttext_load_error = "missing_model"
            return None
        try:
            import fasttext  # type: ignore[import-not-found]
        except ImportError:
            self._fasttext_load_error = "missing_package"
            return None
        self._fasttext_model = fasttext.load_model(str(self.fasttext_model_path))
        return self._fasttext_model


def train_default_model(path: Path = DEFAULT_MODEL_PATH) -> LocalMessageFilter:
    model = LocalMessageFilter.train(SEED_TRAINING_SAMPLES)
    model.save(path)
    return model


def load_or_train_model(path: Path = DEFAULT_MODEL_PATH) -> LocalMessageFilter:
    if path.exists():
        return LocalMessageFilter.load(path)
    return train_default_model(path)


def load_or_train_hybrid_filter(
    path: Path = DEFAULT_MODEL_PATH,
    *,
    fasttext_model_path: Path = DEFAULT_FASTTEXT_MODEL_PATH,
    fasttext_confidence: float = 0.7,
) -> HybridMessageFilter:
    return HybridMessageFilter(
        load_or_train_model(path),
        fasttext_model_path=fasttext_model_path,
        fasttext_invalid_confidence=fasttext_confidence,
        fasttext_valid_confidence=fasttext_confidence,
        fasttext_review_confidence=fasttext_confidence,
    )


def load_samples(path: Path) -> list[tuple[str, str]]:
    samples: list[tuple[str, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        text = str(payload.get("text") or "").strip()
        label = str(payload.get("label") or "").strip()
        if text and label in {LABEL_BUSINESS, LABEL_OTHER}:
            samples.append((text, label))
    return samples


def generate_simulated_samples(
    total: int = 10000,
    valid_ratio: float = 0.45,
    *,
    seed: int = 42,
) -> list[tuple[str, str]]:
    rng = random.Random(seed)
    valid_count = int(total * valid_ratio)
    samples: list[tuple[str, str]] = []
    samples.extend((_generate_business_message(rng), LABEL_BUSINESS) for _ in range(valid_count))
    samples.extend((_generate_junk_message(rng), LABEL_OTHER) for _ in range(total - valid_count))
    rng.shuffle(samples)
    return samples


def save_samples(samples: list[tuple[str, str]], path: Path = DEFAULT_DATASET_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for text, label in samples:
            handle.write(json.dumps({"text": text, "label": label}, ensure_ascii=False) + "\n")


def save_fasttext_samples(samples: list[tuple[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for text, label in samples:
            numeric_label = "1" if label == LABEL_BUSINESS else "0"
            handle.write(f"__label__{numeric_label} {_clean_fasttext_text(text)}\n")


def train_evaluate_and_save(
    samples: list[tuple[str, str]],
    *,
    model_path: Path = DEFAULT_MODEL_PATH,
    report_path: Path = DEFAULT_REPORT_PATH,
    threshold: float = 0.65,
    seed: int = 42,
) -> dict[str, Any]:
    train_samples, test_samples = _split_samples(samples, seed=seed)
    evaluation_model = LocalMessageFilter.train(train_samples, threshold=threshold)
    model = LocalMessageFilter.train(samples, threshold=threshold)
    model.save(model_path)
    report = {
        "model_path": str(model_path),
        "model_version": model.model.get("version"),
        "threshold": threshold,
        "total": len(samples),
        "train_size": len(train_samples),
        "test_size": len(test_samples),
        "label_counts": dict(Counter(label for _, label in samples)),
        "metrics": evaluate_model(evaluation_model, test_samples),
        "examples": [
            _prediction_payload(model, text)
            for text in [
                "临汾到郑州煤炭30吨",
                "运城到西安钢材50吨",
                "侯马 9米6高栏 明天太原",
                "渭南 3.5m箱货 随时发车 全国可去",
                "你好",
                "在吗",
                "今天天气真好",
                "加微信看货",
            ]
        ],
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def train_fasttext_model(
    samples: list[tuple[str, str]],
    *,
    model_path: Path = DEFAULT_FASTTEXT_MODEL_PATH,
    train_path: Path | None = None,
    lr: float = 0.5,
    epoch: int = 50,
    word_ngrams: int = 2,
    dim: int = 32,
) -> dict[str, Any]:
    try:
        import fasttext  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("fasttext package is not installed") from exc

    train_path = train_path or model_path.with_suffix(".train.txt")
    save_fasttext_samples(samples, train_path)
    model = fasttext.train_supervised(
        str(train_path),
        lr=lr,
        epoch=epoch,
        wordNgrams=word_ngrams,
        dim=dim,
        loss="softmax",
        minCount=1,
        minn=0,
        maxn=0,
        verbose=0,
    )
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model.save_model(str(model_path))
    result = model.test(str(train_path))
    return {
        "model_path": str(model_path),
        "train_path": str(train_path),
        "train_samples": int(result[0]),
        "precision": round(float(result[1]), 4),
        "recall": round(float(result[2]), 4),
    }


def evaluate_model(model: LocalMessageFilter, samples: list[tuple[str, str]]) -> dict[str, Any]:
    tp = tn = fp = fn = 0
    for text, label in samples:
        predicted = model.predict(text).is_business
        actual = label == LABEL_BUSINESS
        if predicted and actual:
            tp += 1
        elif predicted and not actual:
            fp += 1
        elif not predicted and actual:
            fn += 1
        else:
            tn += 1
    total = max(len(samples), 1)
    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    f1 = 2 * precision * recall / max(precision + recall, 1e-9)
    return {
        "accuracy": round((tp + tn) / total, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "api_call_rate": round((tp + fp) / total, 4),
        "confusion_matrix": {"tp": tp, "tn": tn, "fp": fp, "fn": fn},
    }


def evaluate_filter(model: Any, samples: list[tuple[str, str]]) -> dict[str, Any]:
    tp = tn = fp = fn = 0
    for text, label in samples:
        predicted = model.predict(text).is_business
        actual = label == LABEL_BUSINESS
        if predicted and actual:
            tp += 1
        elif predicted and not actual:
            fp += 1
        elif not predicted and actual:
            fn += 1
        else:
            tn += 1
    total = max(len(samples), 1)
    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    f1 = 2 * precision * recall / max(precision + recall, 1e-9)
    return {
        "accuracy": round((tp + tn) / total, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "api_call_rate": round((tp + fp) / total, 4),
        "confusion_matrix": {"tp": tp, "tn": tn, "fp": fp, "fn": fn},
    }


def _split_samples(
    samples: list[tuple[str, str]],
    *,
    test_ratio: float = 0.2,
    seed: int = 42,
) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    rng = random.Random(seed)
    grouped = {
        LABEL_BUSINESS: [item for item in samples if item[1] == LABEL_BUSINESS],
        LABEL_OTHER: [item for item in samples if item[1] == LABEL_OTHER],
    }
    train: list[tuple[str, str]] = []
    test: list[tuple[str, str]] = []
    for values in grouped.values():
        rng.shuffle(values)
        split_at = int(len(values) * (1 - test_ratio))
        train.extend(values[:split_at])
        test.extend(values[split_at:])
    rng.shuffle(train)
    rng.shuffle(test)
    return train, test


def _generate_business_message(rng: random.Random) -> str:
    from_city = rng.choice(ALL_CITIES)
    to_city = rng.choice([city for city in ALL_CITIES if city != from_city])
    goods = rng.choice(GOODS)
    weight = rng.choice([5, 8, 10, 15, 20, 25, 30, 32, 35, 40, 50, 60, 80])
    truck_length = rng.choice(TRUCK_LENGTHS)
    truck_type = rng.choice(TRUCK_TYPES)
    templates = [
        f"{from_city}到{to_city}{goods}{weight}吨",
        f"{from_city}发{to_city}{goods}{weight}吨",
        f"从{from_city}拉{goods}{weight}吨到{to_city}",
        f"{goods}{weight}吨 {from_city}到{to_city}",
        f"求车：{from_city}到{to_city}，{goods}{weight}吨",
        f"{from_city}->{to_city} {goods} {weight}吨 明天装车",
        f"有货{goods}{weight}吨，{from_city}去{to_city}",
        f"{from_city} {truck_length}{truck_type} 有车 去{to_city}",
        f"车在{from_city} {truck_length}{truck_type} 找{to_city}方向货",
        f"{truck_length}{truck_type} 车在{from_city} 随时发车 全国可去",
        f"{from_city} {truck_length}{truck_type} 随时可走 全国可跑",
        f"{truck_length}{truck_type} 回程车 {from_city}到{to_city}",
        f"{from_city}到{to_city} {truck_length}{truck_type} {goods}{weight}吨",
        f"改{to_city}，还是{goods}{weight}吨",
        f"这票{goods}不发了",
        f"车坏了，{from_city}去不了了",
    ]
    return rng.choice(templates)


def _generate_junk_message(rng: random.Random) -> str:
    if rng.random() < 0.3:
        city = rng.choice(ALL_CITIES)
        value = rng.randint(1, 100)
        return rng.choice(
            [
                f"{city}天气真好",
                f"{city}吃饭了吗",
                f"今天{value}度",
                f"{city}你好",
                f"{city}哈哈",
                f"去{city}玩",
                f"{city}的{value}吨问题",
            ]
        )
    return rng.choice(JUNK_TEMPLATES)


def _prediction_payload(model: LocalMessageFilter, text: str) -> dict[str, Any]:
    prediction = model.predict(text)
    return {
        "text": text,
        "is_business": prediction.is_business,
        "confidence": prediction.confidence,
    }


def _hybrid_prediction(
    is_business: bool,
    confidence: float,
    nb_prediction: LocalFilterPrediction,
    ft_label: str,
    strategy: str,
    ft_confidence: float | None = None,
) -> LocalFilterPrediction:
    return LocalFilterPrediction(
        is_business=is_business,
        confidence=round(confidence, 4),
        positive_score=nb_prediction.positive_score,
        negative_score=nb_prediction.negative_score,
        model_version=nb_prediction.model_version,
        strategy=strategy,
        fasttext_label=ft_label,
        fasttext_confidence=round(ft_confidence if ft_confidence is not None else confidence, 4),
    )


def _clean_fasttext_text(text: str) -> str:
    normalized = re.sub(r"\s+", "", str(text or "").strip().lower())
    tokens = re.findall(r"\d+(?:\.\d+)?|[a-z]+|[\u4e00-\u9fff]", normalized)
    return " ".join(tokens) or "-"


def _features(text: str) -> Counter[str]:
    normalized = re.sub(r"\s+", "", str(text or "").strip().lower())
    if not normalized:
        return Counter()
    features: Counter[str] = Counter()
    for char in normalized:
        if "\u4e00" <= char <= "\u9fff":
            features[f"c:{char}"] += 1
    for width in (2, 3):
        for index in range(0, max(len(normalized) - width + 1, 0)):
            gram = normalized[index : index + width]
            if any("\u4e00" <= char <= "\u9fff" for char in gram):
                features[f"g{width}:{gram}"] += 1
    for token in re.findall(r"[a-z]+|\d+(?:\.\d+)?|[\u4e00-\u9fff]+", normalized):
        features[f"t:{token}"] += 1
    for pattern, name in [
        (r"\d+(?:\.\d+)?吨|\d+(?:\.\d+)?t", "weight"),
        (r"\d+(?:\.\d+)?米", "truck_length"),
        (r"\d+(?:\.\d+)?元|\d+(?:\.\d+)?块", "price"),
        (r"1[3-9]\d{9}", "phone"),
        (r"到|去|发往|至", "route_sep"),
    ]:
        if re.search(pattern, normalized):
            features[f"p:{name}"] += 1
    return features


def _sigmoid(value: float) -> float:
    if value >= 50:
        return 1.0
    if value <= -50:
        return 0.0
    return 1 / (1 + math.exp(-value))
