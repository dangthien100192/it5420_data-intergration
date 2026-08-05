from __future__ import annotations

import re
import unicodedata
from typing import Any, Callable

from integration.normalize import normalize_brand, normalize_text, normalize_unit_value


def identity(value: Any, **_: Any) -> Any:
    return value


def text(value: Any, **_: Any) -> str | None:
    if value is None:
        return None
    result = re.sub(r"\s+", " ", str(value)).strip()
    return result or None


def lowercase(value: Any, **_: Any) -> str | None:
    result = text(value)
    return result.lower() if result else None


def no_accent(value: Any, **_: Any) -> str | None:
    result = text(value)
    if not result:
        return None
    normalized = unicodedata.normalize("NFD", result)
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn").replace("đ", "d").replace("Đ", "D")


def integer_price(value: Any, **_: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    digits = re.sub(r"[^0-9]", "", str(value))
    return int(digits) if digits else None


def list_text(value: Any, **_: Any) -> list[str]:
    if value is None:
        return []
    values = value if isinstance(value, list) else [value]
    output: list[str] = []
    for item in values:
        cleaned = text(item)
        if cleaned and cleaned not in output:
            output.append(cleaned)
    return output


def normalized_brand(value: Any, **_: Any) -> str | None:
    return normalize_brand(text(value))


def normalized_title(value: Any, **_: Any) -> str | None:
    return normalize_text(text(value))


def unit(value: Any, target_unit: str | None = None, **_: Any) -> Any:
    return normalize_unit_value(value, target_unit=target_unit)


def category(value: Any, category_map: dict[str, str] | None = None, **_: Any) -> str | None:
    cleaned = lowercase(value)
    if not cleaned:
        return None
    for token, canonical in (category_map or {}).items():
        if token.lower() in cleaned:
            return canonical
    return text(value)


def first_non_empty(value: Any, fallback_values: list[Any] | None = None, **_: Any) -> Any:
    if value not in (None, "", [], {}):
        return value
    for candidate in fallback_values or []:
        if candidate not in (None, "", [], {}):
            return candidate
    return None


TRANSFORMS: dict[str, Callable[..., Any]] = {
    "identity": identity,
    "text": text,
    "lowercase": lowercase,
    "no_accent": no_accent,
    "integer_price": integer_price,
    "list_text": list_text,
    "normalize_brand": normalized_brand,
    "normalize_title": normalized_title,
    "normalize_unit": unit,
    "normalize_category": category,
    "first_non_empty": first_non_empty,
}
