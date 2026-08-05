from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Mapping

from rapidfuzz.fuzz import ratio, token_set_ratio

from integration.normalize import normalize_attribute, normalize_text, numeric_tokens


@dataclass
class ProductRecord:
    title: str
    brand: str | None = None
    model: str | None = None
    storage: str | int | float | None = None
    ram: str | int | float | None = None
    category: str | None = None
    price: int | float | None = None
    source: str | None = None
    source_product_id: str | None = None
    embedding: list[float] | None = None

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "ProductRecord":
        return cls(
            title=str(value.get("title") or value.get("normalized_title") or ""),
            brand=value.get("brand") or value.get("normalized_brand"),
            model=value.get("model") or value.get("normalized_model"),
            storage=value.get("storage_gb") if value.get("storage_gb") is not None else value.get("storage"),
            ram=value.get("ram_gb") if value.get("ram_gb") is not None else value.get("ram"),
            category=value.get("category") or value.get("normalized_category"),
            price=value.get("price"),
            source=value.get("source"),
            source_product_id=value.get("source_product_id"),
            embedding=value.get("embedding"),
        )


FEATURE_NAMES = [
    "title_ratio",
    "title_token_set",
    "title_jaccard",
    "title_length_ratio",
    "model_ratio",
    "model_token_set",
    "brand_exact",
    "model_exact",
    "storage_exact",
    "ram_exact",
    "category_exact",
    "price_similarity",
    "price_log_distance",
    "numeric_token_jaccard",
    "embedding_cosine",
    "brand_conflict",
    "model_conflict",
    "model_variant_conflict",
    "model_number_conflict",
    "storage_conflict",
    "ram_conflict",
    "category_conflict",
]


def jaccard(a: Any, b: Any) -> float:
    left, right = set(normalize_text(a).split()), set(normalize_text(b).split())
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def exact(a: Any, b: Any) -> float:
    if a in (None, "") or b in (None, ""):
        return 0.0
    return float(normalize_attribute(a) == normalize_attribute(b))


def conflict(a: Any, b: Any) -> float:
    if a in (None, "") or b in (None, ""):
        return 0.0
    return float(normalize_attribute(a) != normalize_attribute(b))


def price_similarity(a: int | float | None, b: int | float | None) -> float:
    if not a or not b or a <= 0 or b <= 0:
        return 0.0
    return min(float(a), float(b)) / max(float(a), float(b))


def price_log_distance(a: int | float | None, b: int | float | None) -> float:
    if not a or not b or a <= 0 or b <= 0:
        return 0.0
    return min(abs(math.log(float(a)) - math.log(float(b))), 5.0) / 5.0


def length_ratio(a: Any, b: Any) -> float:
    left, right = normalize_text(a), normalize_text(b)
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return min(len(left), len(right)) / max(len(left), len(right))


def set_jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)



def embedding_cosine(a: list[float] | None, b: list[float] | None) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(float(x) * float(y) for x, y in zip(a, b))
    left_norm = math.sqrt(sum(float(x) * float(x) for x in a))
    right_norm = math.sqrt(sum(float(y) * float(y) for y in b))
    if not left_norm or not right_norm:
        return 0.0
    return max(-1.0, min(1.0, dot / (left_norm * right_norm)))



_VARIANT_PHRASES = (
    "pro max",
    "pro",
    "ultra",
    "plus",
    "mini",
    "max",
    "air",
    "lite",
    "fe",
    "se",
)


def model_variant_signature(value: Any) -> set[str]:
    text = f" {normalize_text(value)} "
    result: set[str] = set()
    if " pro max " in text:
        result.add("pro max")
        text = text.replace(" pro max ", " ")
    for phrase in _VARIANT_PHRASES:
        if phrase == "pro max":
            continue
        if f" {phrase} " in text:
            result.add(phrase)
    return result


def model_number_signature(value: Any) -> set[str]:
    numbers: set[str] = set()
    for token in normalize_text(value).split():
        if token in {"4g", "5g"}:
            continue
        numbers.update(re.findall(r"\d+", token))
    return numbers


def strong_model_conflicts(a: Any, b: Any) -> tuple[float, float]:
    if a in (None, "") or b in (None, ""):
        return 0.0, 0.0
    left_variants = model_variant_signature(a)
    right_variants = model_variant_signature(b)
    variant_conflict = float(left_variants != right_variants and bool(left_variants or right_variants))

    left_numbers = model_number_signature(a)
    right_numbers = model_number_signature(b)
    number_conflict = float(bool(left_numbers and right_numbers and left_numbers != right_numbers))
    return variant_conflict, number_conflict

def pair_features(a: ProductRecord, b: ProductRecord) -> dict[str, float]:
    model_ratio = ratio(normalize_text(a.model), normalize_text(b.model)) / 100.0 if a.model and b.model else 0.0
    model_token = token_set_ratio(normalize_text(a.model), normalize_text(b.model)) / 100.0 if a.model and b.model else 0.0
    model_variant_conflict, model_number_conflict = strong_model_conflicts(a.model, b.model)
    return {
        "title_ratio": ratio(normalize_text(a.title), normalize_text(b.title)) / 100.0,
        "title_token_set": token_set_ratio(normalize_text(a.title), normalize_text(b.title)) / 100.0,
        "title_jaccard": jaccard(a.title, b.title),
        "title_length_ratio": length_ratio(a.title, b.title),
        "model_ratio": model_ratio,
        "model_token_set": model_token,
        "brand_exact": exact(a.brand, b.brand),
        "model_exact": exact(a.model, b.model),
        "storage_exact": exact(a.storage, b.storage),
        "ram_exact": exact(a.ram, b.ram),
        "category_exact": exact(a.category, b.category),
        "price_similarity": price_similarity(a.price, b.price),
        "price_log_distance": price_log_distance(a.price, b.price),
        "numeric_token_jaccard": set_jaccard(numeric_tokens(a.title), numeric_tokens(b.title)),
        "embedding_cosine": embedding_cosine(a.embedding, b.embedding),
        "brand_conflict": conflict(a.brand, b.brand),
        "model_conflict": float(bool(a.model and b.model and model_token < 0.48)),
        "model_variant_conflict": model_variant_conflict,
        "model_number_conflict": model_number_conflict,
        "storage_conflict": conflict(a.storage, b.storage),
        "ram_conflict": conflict(a.ram, b.ram),
        "category_conflict": conflict(a.category, b.category),
    }


def must_not_link(a: ProductRecord, b: ProductRecord, features: dict[str, float] | None = None) -> tuple[bool, list[str]]:
    values = features or pair_features(a, b)
    reasons: list[str] = []
    if values["brand_conflict"]:
        reasons.append("brand_conflict")
    if values["category_conflict"]:
        reasons.append("category_conflict")
    if values.get("model_variant_conflict"):
        reasons.append("model_variant_conflict")
    if values.get("model_number_conflict"):
        reasons.append("model_number_conflict")
    if values["storage_conflict"]:
        reasons.append("storage_conflict")
    if values["ram_conflict"]:
        reasons.append("ram_conflict")
    # Model conflict is strong only when both names are informative and title similarity is not high.
    if values["model_conflict"] and values["title_token_set"] < 0.72:
        reasons.append("model_conflict")
    return bool(reasons), reasons


def rule_probability(features: Mapping[str, float]) -> float:
    hard_conflict_names = (
        "brand_conflict",
        "category_conflict",
        "model_variant_conflict",
        "model_number_conflict",
        "storage_conflict",
        "ram_conflict",
    )
    if any(features.get(name, 0.0) >= 1.0 for name in hard_conflict_names):
        return 0.0

    score = (
        0.22 * features.get("title_token_set", 0.0)
        + 0.12 * features.get("title_ratio", 0.0)
        + 0.10 * features.get("title_jaccard", 0.0)
        + 0.16 * max(features.get("model_token_set", 0.0), features.get("model_exact", 0.0))
        + 0.10 * features.get("brand_exact", 0.0)
        + 0.06 * features.get("category_exact", 0.0)
        + 0.05 * features.get("storage_exact", 0.0)
        + 0.03 * features.get("ram_exact", 0.0)
        + 0.04 * features.get("price_similarity", 0.0)
        + 0.02 * features.get("numeric_token_jaccard", 0.0)
        + 0.10 * max(0.0, features.get("embedding_cosine", 0.0))
    )
    if features.get("model_conflict", 0.0):
        score -= 0.25

    # Exact-SKU floor:
    # A source may omit RAM or append storage to the title, so a plain weighted
    # sum can leave an otherwise exact SKU below the default 0.85 threshold.
    # Require exact brand/category/model/storage and a strong title overlap.
    # Storage conflicts remain hard negatives above, therefore this floor does
    # not merge 256GB with 512GB/1TB/2TB variants.
    model_compatible = (
        features.get("model_exact", 0.0) >= 1.0
        or (
            features.get("model_token_set", 0.0) >= 0.95
            and features.get("model_ratio", 0.0) >= 0.85
            and features.get("title_token_set", 0.0) >= 0.90
        )
    )
    exact_sku = (
        features.get("brand_exact", 0.0) >= 1.0
        and features.get("category_exact", 0.0) >= 1.0
        and model_compatible
        and features.get("storage_exact", 0.0) >= 1.0
        and features.get("title_token_set", 0.0) >= 0.85
        and features.get("price_similarity", 0.0) >= 0.90
    )
    if exact_sku:
        score = max(score, 0.95)

    return max(0.0, min(1.0, score))
