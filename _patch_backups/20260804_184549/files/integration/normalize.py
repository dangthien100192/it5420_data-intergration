from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable

BRAND_ALIASES = {
    "apple": "Apple",
    "iphone": "Apple",
    "macbook": "Apple",
    "samsung": "Samsung",
    "xiaomi": "Xiaomi",
    "redmi": "Xiaomi",
    "oppo": "OPPO",
    "vivo": "vivo",
    "realme": "realme",
    "honor": "HONOR",
    "nokia": "Nokia",
    "asus": "ASUS",
    "acer": "Acer",
    "dell": "Dell",
    "lenovo": "Lenovo",
    "hp": "HP",
    "msi": "MSI",
    "huawei": "Huawei",
    "tecno": "Tecno",
    "infinix": "Infinix",
    "motorola": "Motorola",
}

CATEGORY_ALIASES = {
    "dien thoai": "PHONE",
    "smartphone": "PHONE",
    "phone": "PHONE",
    "laptop": "LAPTOP",
    "may tinh xach tay": "LAPTOP",
    "tablet": "TABLET",
    "may tinh bang": "TABLET",
    "dong ho": "WATCH",
    "smartwatch": "WATCH",
    "watch": "WATCH",
    "tai nghe": "AUDIO",
    "phu kien": "ACCESSORY",
}

NOISE_PATTERNS = (
    r"\bchính hãng\b",
    r"\bvn/a\b",
    r"\bquốc tế\b",
    r"\bnew seal\b",
    r"\btrả góp\s*0%?\b",
    r"\bgiá rẻ\b",
    r"\bkhuyến mãi\b",
    r"\bmua ngay\b",
)

CAPACITY_RE = re.compile(r"(?<!\d)(\d+(?:[.,]\d+)?)\s*(tb|gb|mb)(?![a-z])", re.I)
RAM_RE = re.compile(r"(?:(?:ram)\s*)?(\d+(?:[.,]\d+)?)\s*(gb)(?:\s*ram)?", re.I)


def clean_text(value: Any) -> str | None:
    if value is None:
        return None
    value = re.sub(r"\s+", " ", str(value)).strip()
    return value or None


def strip_accents(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value)
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn").replace("đ", "d").replace("Đ", "D")


def fold_text(value: Any) -> str:
    cleaned = clean_text(value) or ""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", strip_accents(cleaned).lower())).strip()


def normalize_text(value: Any) -> str:
    value = clean_text(value)
    if not value:
        return ""
    value = unicodedata.normalize("NFC", value).lower()
    value = value.replace("–", "-").replace("—", "-")
    for pattern in NOISE_PATTERNS:
        value = re.sub(pattern, " ", value, flags=re.I)
    value = re.sub(r"\b(điện thoại|smartphone|máy tính xách tay)\b", " ", value)
    value = re.sub(r"(?<=\d)\s*(gb|tb|mb|mah|hz|w)\b", r"\1", value, flags=re.I)
    value = re.sub(r"[^0-9a-zà-ỹđ+./-]+", " ", value, flags=re.I)
    return re.sub(r"\s+", " ", value).strip()


def normalize_attribute(value: Any) -> str:
    return normalize_text(value).replace(" ", "")


def normalize_brand(value: Any) -> str | None:
    cleaned = fold_text(value)
    if not cleaned:
        return None
    for alias, canonical in BRAND_ALIASES.items():
        if re.search(rf"(?:^|\s){re.escape(alias)}(?:$|\s)", cleaned):
            return canonical
    return clean_text(value)


def infer_brand(title: Any, explicit_brand: Any = None) -> str | None:
    return normalize_brand(explicit_brand) or normalize_brand(title)


def normalize_category(value: Any) -> str | None:
    folded = fold_text(value)
    if not folded:
        return None
    for alias, canonical in CATEGORY_ALIASES.items():
        if alias in folded:
            return canonical
    return clean_text(value).upper().replace(" ", "_")


def normalize_unit_value(value: Any, target_unit: str | None = None) -> dict[str, Any] | None:
    if value is None:
        return None
    if isinstance(value, dict) and "value" in value:
        return value
    text = clean_text(value)
    if not text:
        return None
    match = re.search(r"(-?\d+(?:[.,]\d+)?)\s*(tb|gb|mb|mah|hz|w|inch|\")?", text, flags=re.I)
    if not match:
        return {"value": text, "unit": target_unit}
    number = float(match.group(1).replace(",", "."))
    unit = (match.group(2) or target_unit or "").replace('"', "inch").upper()
    if unit == "TB" and target_unit and target_unit.upper() == "GB":
        number *= 1024
        unit = "GB"
    if unit == "MB" and target_unit and target_unit.upper() == "GB":
        number /= 1024
        unit = "GB"
    if number.is_integer():
        number = int(number)
    return {"value": number, "unit": unit or target_unit}


def _capacity_to_gb(number: float, unit: str) -> int | float:
    unit = unit.upper()
    if unit == "TB":
        number *= 1024
    elif unit == "MB":
        number /= 1024
    return int(number) if float(number).is_integer() else round(number, 3)


def extract_capacities_gb(value: Any) -> list[int | float]:
    text = clean_text(value) or ""
    result: list[int | float] = []
    for number, unit in CAPACITY_RE.findall(text):
        parsed = _capacity_to_gb(float(number.replace(",", ".")), unit)
        if parsed not in result:
            result.append(parsed)
    return result


def first_numeric_value(values: Iterable[Any]) -> int | float | None:
    for value in values:
        if isinstance(value, dict):
            value = value.get("value")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return value
    return None


def extract_ram_storage(
    title: Any,
    specifications: dict[str, Any] | None = None,
    canonical_specifications: dict[str, Any] | None = None,
    description: Any = None,
) -> tuple[int | float | None, int | float | None]:
    specs = specifications or {}
    canonical = canonical_specifications or {}

    ram = first_numeric_value([canonical.get("ram_gb")])
    storage = first_numeric_value([canonical.get("storage_gb")])

    for key, raw in specs.items():
        folded = fold_text(key)
        values = extract_capacities_gb(raw)
        if not values:
            continue
        if ram is None and "ram" in folded:
            ram = values[0]
        if storage is None and any(token in folded for token in ("bo nho trong", "dung luong", "rom", "ssd", "o cung", "storage")):
            storage = max(values)

    capacities = extract_capacities_gb(title)
    normalized_title = normalize_text(title)
    explicit_ram = re.search(r"\bram\s*(\d+(?:[.,]\d+)?)gb\b|\b(\d+(?:[.,]\d+)?)gb\s*ram\b", normalized_title, re.I)
    if ram is None and explicit_ram:
        ram = float(next(group for group in explicit_ram.groups() if group).replace(",", "."))
        if float(ram).is_integer():
            ram = int(ram)

    if capacities:
        # Product titles commonly use "8GB 256GB": the smaller capacity is RAM
        # and capacities >= 32GB are storage. A lone 4/6/8/12/16GB token is
        # normally RAM, so it must never be promoted to storage.
        sorted_unique = sorted(set(capacities))
        if storage is None:
            storage_candidates = [value for value in capacities if value >= 32]
            storage = max(storage_candidates) if storage_candidates else None
        if ram is None:
            ram_candidates = [value for value in sorted_unique if value <= 32 and value != storage]
            if len(sorted_unique) >= 2 or (len(sorted_unique) == 1 and storage is None):
                ram = max(ram_candidates) if ram_candidates else None

    # Some product titles expose only RAM, while the selected storage appears in
    # the description as "12GB/512GB" or "12GB 512GB". Use this only when
    # storage is still missing and exactly one storage-sized capacity is present,
    # avoiding descriptions that list many selectable variants.
    if storage is None and description:
        description_capacities = extract_capacities_gb(description)
        description_storage = sorted({value for value in description_capacities if value >= 32})
        if len(description_storage) == 1:
            storage = description_storage[0]
        if ram is None:
            description_ram = sorted({value for value in description_capacities if value <= 32})
            if len(description_ram) == 1:
                ram = description_ram[0]

    return ram, storage


def extract_model(title: Any, brand: Any = None, ram_gb: Any = None, storage_gb: Any = None) -> str | None:
    value = normalize_text(title)
    if not value:
        return None

    brand_folded = fold_text(brand)
    for token in brand_folded.split():
        if len(token) > 1:
            value = re.sub(rf"\b{re.escape(token)}\b", " ", value, flags=re.I)

    value = re.sub(r"\b(?:ram\s*)?\d+(?:[.,]\d+)?(?:gb|tb|mb)(?:\s*ram)?\b", " ", value, flags=re.I)
    value = re.sub(r"\b(?:màu|color)\s+[\wà-ỹđ-]+\b", " ", value, flags=re.I)
    value = re.sub(r"\b(?:wifi|5g|4g)\b", lambda m: m.group(0) if m.group(0).lower() in {"5g", "4g"} else " ", value, flags=re.I)
    value = re.sub(r"\b(?:điện thoại|laptop|tablet|máy tính bảng|đồng hồ)\b", " ", value, flags=re.I)
    value = re.sub(r"\s+", " ", value).strip(" -/,")
    return value or normalize_text(title)


def numeric_tokens(value: Any) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?", normalize_text(value)))
