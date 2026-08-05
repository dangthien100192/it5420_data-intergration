import hashlib
import json
import re
import unicodedata
from typing import Any, Iterable
from urllib.parse import urljoin, urlsplit, urlunsplit


SPACE_RE = re.compile(r"\s+")
PRICE_TOKEN_RE = re.compile(
    r"(?<!\d)(?:\d{1,3}(?:[.,\s]\d{3}){1,3}|\d{4,10})(?:[.,]0{1,2})?(?!\d)"
)

# Giá sản phẩm điện tử theo VND. Giới hạn này đồng thời ngăn dữ liệu bị nối
# từ nhiều node HTML thành một số quá lớn, vượt giới hạn int64 của BSON.
MIN_VALID_PRICE = 1_000
MAX_VALID_PRICE = 1_000_000_000


def clean_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        value = " ".join(str(x) for x in value if x is not None)
    value = unicodedata.normalize("NFC", str(value))
    value = SPACE_RE.sub(" ", value).strip()
    return value or None


def _valid_price(value: int) -> int | None:
    return value if MIN_VALID_PRICE <= value <= MAX_VALID_PRICE else None


def parse_price(value: Any) -> int | None:
    """Parse one VND price safely.

    Lists/tuples are evaluated element by element instead of being concatenated.
    This prevents values such as ``490.000``, ``22.000.000`` and ``33.000.000``
    from becoming one giant integer.
    """
    if value is None or isinstance(value, bool):
        return None

    if isinstance(value, (list, tuple)):
        for part in value:
            parsed = parse_price(part)
            if parsed is not None:
                return parsed
        return None

    if isinstance(value, (int, float)):
        return _valid_price(int(value))

    text = clean_text(value)
    if not text:
        return None

    # JSON-LD often exposes values such as 24990000.00.
    compact = re.sub(r"[^0-9.,]", "", text)
    decimal_match = re.fullmatch(r"(\d+)[.,](0{1,2})", compact)
    if decimal_match:
        return _valid_price(int(decimal_match.group(1)))

    # Parse each token independently. Never remove all non-digits from an
    # arbitrary multi-price string because that silently concatenates prices.
    for token in PRICE_TOKEN_RE.findall(text):
        integer_part = re.sub(r"[.,]0{1,2}$", "", token)
        digits = re.sub(r"\D", "", integer_part)
        if not digits:
            continue
        parsed = _valid_price(int(digits))
        if parsed is not None:
            return parsed

    # A plain numeric string may not be captured when it is surrounded by
    # unusual Unicode punctuation; retain a conservative final fallback.
    if re.fullmatch(r"\d{4,10}", compact):
        return _valid_price(int(compact))

    return None


def parse_price_candidates(values: Any) -> list[int]:
    """Return all distinct valid price candidates, preserving source order."""
    if values is None:
        return []
    if not isinstance(values, (list, tuple)):
        values = [values]

    result: list[int] = []
    seen: set[int] = set()
    for raw in values:
        text = clean_text(raw)
        if not text:
            continue
        tokens = PRICE_TOKEN_RE.findall(text) or [text]
        for token in tokens:
            price = parse_price(token)
            if price is not None and price not in seen:
                seen.add(price)
                result.append(price)
    return result


def choose_original_price(candidates: Iterable[int], current_price: int | None) -> int | None:
    """Choose the closest plausible list price above the current price."""
    valid = sorted({p for p in candidates if _valid_price(p) is not None})
    if not valid:
        return None
    if current_price is None:
        return valid[0]

    # Avoid selecting unrelated prices elsewhere on the page.
    plausible = [p for p in valid if current_price < p <= current_price * 5]
    return plausible[0] if plausible else None


def unique(values: Iterable[Any]) -> list[Any]:
    result = []
    seen = set()
    for value in values:
        if value is None:
            continue
        marker = json.dumps(value, sort_keys=True, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)
        if marker not in seen:
            seen.add(marker)
            result.append(value)
    return result


def normalize_url(url: str, base_url: str | None = None) -> str:
    absolute = urljoin(base_url or "", url)
    parts = urlsplit(absolute)
    # Tracking parameters are intentionally discarded for stable IDs.
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path, "", ""))


def stable_hash(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
