import json
import re
from collections.abc import Iterator
from typing import Any

from product_crawler.utils.text import clean_text, parse_price, unique


COMMENT_RE = re.compile(r"^\s*<!--|-->\s*$")


def _load_json_loose(text: str) -> Any | None:
    text = COMMENT_RE.sub("", text.strip()).strip().rstrip(";")
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Some pages concatenate JSON objects. Decoder.raw_decode safely reads the first.
        try:
            value, _ = json.JSONDecoder().raw_decode(text)
            return value
        except json.JSONDecodeError:
            return None


def walk_json(value: Any) -> Iterator[dict]:
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk_json(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_json(child)


def jsonld_objects(response) -> Iterator[dict]:
    for raw in response.css('script[type="application/ld+json"]::text').getall():
        value = _load_json_loose(raw)
        if value is not None:
            yield from walk_json(value)


def schema_type(obj: dict) -> set[str]:
    value = obj.get("@type")
    if isinstance(value, str):
        return {value.lower()}
    if isinstance(value, list):
        return {str(x).lower() for x in value}
    return set()


def find_product_schema(response) -> dict | None:
    candidates = [obj for obj in jsonld_objects(response) if "product" in schema_type(obj)]
    if not candidates:
        return None
    return max(candidates, key=lambda x: len(x.keys()))


def find_breadcrumbs(response) -> list[str]:
    for obj in jsonld_objects(response):
        if "breadcrumblist" not in schema_type(obj):
            continue
        items = obj.get("itemListElement") or []
        names = []
        for item in items:
            if not isinstance(item, dict):
                continue
            inner = item.get("item")
            name = item.get("name")
            if isinstance(inner, dict):
                name = name or inner.get("name")
            name = clean_text(name)
            if name:
                names.append(name)
        return unique(names)
    return []


def brand_name(product: dict) -> str | None:
    brand = product.get("brand")
    if isinstance(brand, dict):
        return clean_text(brand.get("name"))
    return clean_text(brand)


def image_urls(product: dict) -> list[str]:
    images = product.get("image") or []
    if isinstance(images, str):
        images = [images]
    elif isinstance(images, dict):
        images = [images.get("url") or images.get("contentUrl")]
    result = []
    for image in images:
        if isinstance(image, dict):
            image = image.get("url") or image.get("contentUrl")
        image = clean_text(image)
        if image:
            result.append(image)
    return unique(result)


def _offers(product: dict) -> list[dict]:
    offers = product.get("offers") or []
    if isinstance(offers, dict):
        if isinstance(offers.get("offers"), list):
            offers = offers["offers"]
        else:
            offers = [offers]
    return [x for x in offers if isinstance(x, dict)]


def offer_values(product: dict) -> dict:
    offers = _offers(product)
    prices = []
    currency = None
    availability = None
    for offer in offers:
        for key in ("price", "lowPrice", "highPrice"):
            value = parse_price(offer.get(key))
            if value is not None:
                prices.append(value)
        currency = currency or clean_text(offer.get("priceCurrency"))
        availability = availability or clean_text(offer.get("availability"))
    return {
        "price": min(prices) if prices else None,
        "original_price": max(prices) if len(set(prices)) > 1 else None,
        "currency": currency,
        "availability": availability,
    }


def additional_properties(product: dict) -> dict[str, str]:
    values = {}
    properties = product.get("additionalProperty") or []
    if isinstance(properties, dict):
        properties = [properties]
    for prop in properties:
        if not isinstance(prop, dict):
            continue
        name = clean_text(prop.get("name"))
        value = clean_text(prop.get("value"))
        if name and value:
            values[name] = value
    return values
