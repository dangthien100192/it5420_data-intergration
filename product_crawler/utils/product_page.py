from __future__ import annotations

import re
from typing import Any, Mapping
from urllib.parse import urlsplit


_GENERIC_LISTING_PHRASES = (
    "chính hãng",
    "hàng 100% chính hãng",
    "giá rẻ",
    "giá siêu rẻ",
    "giá tốt",
    "giảm đến",
    "trợ giá",
    "góp 0%",
    "trả góp 0%",
    "có trả góp",
    "mới nhất",
    "nhiều ưu đãi",
    "khuyến mãi hấp dẫn",
    "mua trực tuyến giá rẻ hơn",
    "bảo hành chính hãng",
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
        r"\b(?:iphone|ipad|galaxy|reno|redmi|poco|realme|vivobook|ideapad|macbook|"
        r"thinkpad|inspiron|latitude|legion|nitro|predator|rog|tuf|zenbook|swift|aspire)"
        r"(?:\s+[a-z]+){0,3}\s+[a-z]*\d+[a-z0-9-]*\b",
        re.I,
    ),
    re.compile(r"\b\d+\s*(?:gb|tb)\b", re.I),
    re.compile(r"\b(?:m[1-9]|a\d{2}|s\d{2}|x\d{2,4}|r\d{2,4})\b", re.I),
)

_PLACEHOLDER_IMAGE_FRAGMENTS = (
    "/estore-v2/img/thumb.webp",
    "/thumb.webp",
    "placeholder",
    "no-image",
    "no_image",
    "default-product",
)

_PRICE_TEXT_RE = re.compile(
    r"^\s*\d{1,3}(?:[.\s,]\d{3}){1,3}(?:\s*(?:đ|vnđ|vnd))?\s*$",
    re.I,
)


def _text(value: Any) -> str:
    return " ".join(str(value or "").split()).strip()


def _has_price(record: Mapping[str, Any]) -> bool:
    value = record.get("price")
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def _has_availability(record: Mapping[str, Any]) -> bool:
    return bool(_text(record.get("availability")))


def _has_brand(record: Mapping[str, Any]) -> bool:
    return bool(_text(record.get("brand")))


def _specs(record: Mapping[str, Any]) -> Mapping[str, Any]:
    value = record.get("specifications") or record.get("canonical_specifications") or {}
    return value if isinstance(value, Mapping) else {}


def _has_specs(record: Mapping[str, Any]) -> bool:
    return bool(_specs(record))


def _has_model_signal(title: str) -> bool:
    return any(pattern.search(title) for pattern in _PRODUCT_MODEL_PATTERNS)


def _images(record: Mapping[str, Any]) -> list[str]:
    values = record.get("images") or []
    if isinstance(values, str):
        return [values]
    if isinstance(values, (list, tuple, set)):
        return [_text(value) for value in values if _text(value)]
    return []


def _placeholder_only(record: Mapping[str, Any]) -> bool:
    images = _images(record)
    if not images:
        return True
    return all(
        any(fragment in image.casefold() for fragment in _PLACEHOLDER_IMAGE_FRAGMENTS)
        for image in images
    )


def _looks_like_catalog_specs(record: Mapping[str, Any]) -> bool:
    """Detect a listing price table accidentally parsed as product specs.

    Example observed on the FPT iPad landing page::

        {"iPad Air 11 M2 2024": "17.990.000", ...}

    Several rows whose values are prices describe multiple products, not one
    product's technical specification table.
    """

    specs = _specs(record)
    if len(specs) < 2:
        return False

    price_value_count = 0
    product_like_key_count = 0
    for raw_key, raw_value in specs.items():
        key = _text(raw_key)
        value = _text(raw_value)
        if _PRICE_TEXT_RE.match(value):
            price_value_count += 1
        if _has_model_signal(key) or re.search(r"\b(?:ipad|iphone|macbook|laptop|galaxy)\b", key, re.I):
            product_like_key_count += 1

    if price_value_count >= 2:
        return True
    if product_like_key_count >= 2 and price_value_count >= 1:
        return True
    return False


def _listing_phrase_count(*parts: str) -> int:
    haystack = " ".join(part for part in parts if part).casefold()
    return sum(phrase in haystack for phrase in _GENERIC_LISTING_PHRASES)


def non_product_reasons(record: Mapping[str, Any]) -> list[str]:
    """Return conservative reasons indicating a listing/category page.

    A category or brand landing page may have the same URL depth as a real FPT
    product page, so URL shape alone is insufficient.  The detector combines
    extraction method, price/availability, model evidence, placeholder images,
    marketing copy and catalog-like specification tables.

    The rules remain conservative for temporarily out-of-stock products: a real
    product with a concrete model, genuine image or technical specifications is
    retained even when the current price is missing.
    """

    source = _text(record.get("source")).lower()
    title = _text(record.get("title"))
    description = _text(record.get("description"))
    lowered_title = title.casefold()
    url = _text(record.get("canonical_url") or record.get("url"))
    path = urlsplit(url).path.rstrip("/").lower() if url else ""
    extraction_method = _text(record.get("extraction_method")).casefold()

    reasons: list[str] = []
    if source == "fptshop" and path in _FPT_CATEGORY_ROOTS:
        reasons.append("fptshop_category_root")

    listing_phrase_count = _listing_phrase_count(title, description)
    lacks_model_signal = not _has_model_signal(title)
    no_price = not _has_price(record)
    no_availability = not _has_availability(record)
    no_brand = not _has_brand(record)
    placeholder_only = _placeholder_only(record)
    catalog_specs = _looks_like_catalog_specs(record)
    fallback_only = not extraction_method or extraction_method in {
        "fallback_selectors",
        "fallback",
        "meta_or_selector",
    }

    if catalog_specs:
        reasons.append("catalog_price_table_as_specs")

    # A Product JSON-LD page can legitimately be out of stock.  The strongest
    # FPT false-positive pattern is a fallback-only page with no offer and only
    # a generic thumbnail/marketing copy.
    if source == "fptshop" and no_price and fallback_only:
        generic_title_shape = (
            "fptshop.com.vn" in lowered_title
            or " | " in title
            or listing_phrase_count >= 1
        )
        weak_detail_evidence = (
            (no_availability and no_brand)
            and (placeholder_only or not _has_specs(record) or catalog_specs)
        )
        if lacks_model_signal and generic_title_shape and weak_detail_evidence:
            reasons.append("fptshop_category_landing")

        # Even when the title contains model-like tokens (for example a list of
        # several iPad models), a multi-product price table is still a listing.
        if catalog_specs and (placeholder_only or no_availability):
            reasons.append("fptshop_catalog_listing")

    # Legacy conservative fallback retained for other sources.
    lacks_detail_evidence = (
        no_price
        and not _has_specs(record)
        and no_availability
        and placeholder_only
    )
    if lacks_detail_evidence and lacks_model_signal and listing_phrase_count >= 2:
        reasons.append("generic_listing_page")

    return list(dict.fromkeys(reasons))


_FPT_PRODUCT_SECTIONS = {
    "dien-thoai",
    "may-tinh-xach-tay",
    "laptop",
    "may-tinh-bang",
    "dong-ho-thong-minh",
}

# Brand/family landing pages observed in the FPT sitemap and category pages.
# These URLs have the same path depth as product details, so a regex that only
# checks ``/<category>/<slug>`` is too broad.
_FPT_LISTING_SLUGS = {
    "apple",
    "apple-iphone",
    "apple-ipad",
    "apple-macbook",
    "iphone",
    "ipad",
    "macbook",
    "samsung",
    "oppo",
    "xiaomi",
    "poco",
    "honor",
    "vivo",
    "realme",
    "tecno",
    "nokia",
    "masstel",
    "zte",
    "redmagic",
    "huawei",
    "lenovo",
    "tcl",
    "joystar",
    "asus",
    "acer",
    "dell",
    "hp",
    "msi",
    "gigabyte",
    "microsoft",
    "surface",
    "infinix",
    "itel",
    "nubia",
    "oneplus",
    "motorola",
    "kem-ban-phim",
    "dien-thoai-5g",
    "dien-thoai-4g",
    "dien-thoai-ai",
    "dien-thoai-gap",
    "dien-thoai-gaming",
    "gaming-phone",
    "pho-thong-4g",
    "laptop-gaming",
    "laptop-van-phong",
    "laptop-mong-nhe",
}

_FPT_LISTING_SLUG_PATTERNS = (
    re.compile(r"^dien-thoai-(?:5g|4g|ai|gap|gaming|pho-thong.*)$", re.I),
    re.compile(r"^(?:apple-)?(?:iphone|ipad|macbook)$", re.I),
    re.compile(r"^(?:may-tinh-bang|laptop|dien-thoai)-[a-z]+$", re.I),
    # Product-family collection pages such as xiaomi-poco-series are not
    # individual product details and should not consume the pilot budget.
    re.compile(r"^.+-series$", re.I),
)


def _fpt_path_parts(url: str) -> tuple[str, ...]:
    parsed = urlsplit(_text(url))
    host = (parsed.hostname or "").casefold()
    if host not in {"fptshop.com.vn", "www.fptshop.com.vn"}:
        return ()
    path = parsed.path.strip("/").casefold()
    return tuple(part for part in path.split("/") if part)


def is_fptshop_listing_url(url: str) -> bool:
    """Return True for FPT category, brand and collection landing URLs.

    FPT product and brand landing pages commonly share the same two-segment
    path shape.  This helper filters known taxonomy URLs before Scrapy spends a
    product request on them.  Content-based validation remains the final safety
    layer after download.
    """

    parts = _fpt_path_parts(url)
    if not parts:
        return False

    if len(parts) == 1 and parts[0] in _FPT_PRODUCT_SECTIONS:
        return True

    if len(parts) != 2 or parts[0] not in _FPT_PRODUCT_SECTIONS:
        return False

    slug = parts[1]
    if slug in _FPT_LISTING_SLUGS:
        return True
    if any(pattern.fullmatch(slug) for pattern in _FPT_LISTING_SLUG_PATTERNS):
        return True

    tokens = tuple(token for token in slug.split("-") if token)
    # A one/two-token slug with no number is almost always a brand or product
    # family landing page.  Three-token model slugs such as ``oppo-find-n`` are
    # retained, while known taxonomy phrases above are explicitly blocked.
    if not re.search(r"\d", slug) and len(tokens) <= 2:
        return True

    return False


def is_fptshop_product_candidate_url(url: str) -> bool:
    """Return True when an FPT URL is worth requesting as a product detail."""

    parts = _fpt_path_parts(url)
    return (
        len(parts) == 2
        and parts[0] in _FPT_PRODUCT_SECTIONS
        and not is_fptshop_listing_url(url)
    )


def is_product_record(record: Mapping[str, Any]) -> bool:
    return not non_product_reasons(record)
