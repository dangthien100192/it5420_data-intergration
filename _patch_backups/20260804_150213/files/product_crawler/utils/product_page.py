from __future__ import annotations

import re
from typing import Any, Mapping
from urllib.parse import urlsplit


_GENERIC_LISTING_PHRASES = (
    "chính hãng",
    "giá rẻ",
    "giảm đến",
    "trợ giá",
    "góp 0%",
    "trả góp 0%",
    "mới nhất",
    "nhiều ưu đãi",
)

_FPT_CATEGORY_ROOTS = {
    "/dien-thoai",
    "/may-tinh-xach-tay",
    "/laptop",
    "/may-tinh-bang",
    "/dong-ho-thong-minh",
}

_PRODUCT_MODEL_PATTERNS = (
    re.compile(
        r"\b(?:iphone|ipad|galaxy|reno|redmi|poco|realme|vivobook|ideapad|macbook)"
        r"(?:\s+[a-z]+){0,3}\s+[a-z]*\d+[a-z0-9-]*\b",
        re.I,
    ),
    re.compile(r"\b\d+\s*(?:gb|tb)\b", re.I),
)


def _text(value: Any) -> str:
    return " ".join(str(value or "").split()).strip()


def _has_price(record: Mapping[str, Any]) -> bool:
    value = record.get("price")
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def _has_specs(record: Mapping[str, Any]) -> bool:
    return bool(record.get("specifications") or record.get("canonical_specifications"))


def _has_model_signal(title: str) -> bool:
    return any(pattern.search(title) for pattern in _PRODUCT_MODEL_PATTERNS)


def non_product_reasons(record: Mapping[str, Any]) -> list[str]:
    """Return conservative reasons indicating a listing/category page.

    The detector intentionally requires several simultaneous signals so that an
    temporarily out-of-stock product page is not rejected merely because price
    is missing.
    """

    source = _text(record.get("source")).lower()
    title = _text(record.get("title"))
    lowered_title = title.casefold()
    url = _text(record.get("canonical_url") or record.get("url"))
    path = urlsplit(url).path.rstrip("/").lower() if url else ""

    reasons: list[str] = []
    if source == "fptshop" and path in _FPT_CATEGORY_ROOTS:
        reasons.append("fptshop_category_root")

    listing_phrase_count = sum(phrase in lowered_title for phrase in _GENERIC_LISTING_PHRASES)
    lacks_detail_evidence = not _has_price(record) and not _has_specs(record)
    lacks_model_signal = not _has_model_signal(title)

    # Typical false records observed from FPT brand/category landing pages:
    # "Điện thoại iPhone ... chính hãng, giá rẻ, giảm đến ..."
    if (
        source == "fptshop"
        and lacks_detail_evidence
        and lacks_model_signal
        and listing_phrase_count >= 1
    ):
        reasons.append("fptshop_category_landing")

    # Cross-source fallback for obvious listing pages.  Requiring two marketing
    # phrases keeps this rule conservative for ordinary product pages.
    if lacks_detail_evidence and lacks_model_signal and listing_phrase_count >= 2:
        reasons.append("generic_listing_page")

    return list(dict.fromkeys(reasons))


def is_product_record(record: Mapping[str, Any]) -> bool:
    return not non_product_reasons(record)
