from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from integration.normalize import (
    extract_model,
    extract_ram_storage,
    infer_brand,
    normalize_attribute,
    normalize_category,
    normalize_text,
)
from integration.specification_mapping import map_specifications
from product_crawler.utils.product_page import non_product_reasons


def record_ref(record: dict[str, Any]) -> str:
    return f"{record.get('source', '')}::{record.get('source_product_id', '')}"


def canonical_specification_map(record: dict[str, Any]) -> dict[str, Any]:
    facts = map_specifications(
        str(record.get("source") or ""),
        str(record.get("source_product_id") or ""),
        record.get("specifications") or {},
    )
    result: dict[str, Any] = {}
    for fact in facts:
        key = fact["canonical_key"]
        if key.startswith("other::"):
            continue
        result.setdefault(key, fact["normalized_value"])
    return result


def format_product_text(record: dict[str, Any]) -> str:
    parts = [
        record.get("title"),
        f"thương hiệu {record.get('brand')}" if record.get("brand") else None,
        f"model {record.get('model')}" if record.get("model") else None,
        f"RAM {record.get('ram_gb')}GB" if record.get("ram_gb") is not None else None,
        f"bộ nhớ {record.get('storage_gb')}GB" if record.get("storage_gb") is not None else None,
        f"danh mục {record.get('category')}" if record.get("category") else None,
    ]
    return " | ".join(str(part) for part in parts if part not in (None, ""))


def normalize_product_document(record: dict[str, Any]) -> dict[str, Any]:
    reasons = non_product_reasons(record)
    if reasons:
        raise ValueError(f"Non-product/category record ({', '.join(reasons)}): {record_ref(record)}")

    source = str(record.get("source") or "").strip()
    source_product_id = str(record.get("source_product_id") or "").strip()
    if not source or not source_product_id:
        raise ValueError("Product requires source and source_product_id")

    title = str(record.get("title") or "").strip()
    if not title:
        raise ValueError(f"Product {source}::{source_product_id} requires title")

    canonical_specs = canonical_specification_map(record)
    brand = infer_brand(title, record.get("brand"))
    category = normalize_category(record.get("category") or (record.get("breadcrumbs") or [None])[-1])
    ram_gb, storage_gb = extract_ram_storage(
        title,
        record.get("specifications"),
        canonical_specs,
        record.get("description"),
    )
    model = extract_model(title, brand, ram_gb, storage_gb)
    ref = f"{source}::{source_product_id}"

    normalized = {
        "_id": ref,
        "record_ref": ref,
        "source": source,
        "source_product_id": source_product_id,
        "url": record.get("url"),
        "title": title,
        "normalized_title": normalize_text(title),
        "brand": brand,
        "normalized_brand": normalize_attribute(brand),
        "category": category,
        "normalized_category": normalize_attribute(category),
        "model": model,
        "normalized_model": normalize_attribute(model),
        "ram_gb": ram_gb,
        "storage_gb": storage_gb,
        "colors": list(record.get("colors") or []),
        "price": record.get("price"),
        "original_price": record.get("original_price"),
        "currency": record.get("currency"),
        "availability": record.get("availability"),
        "images": list(record.get("images") or []),
        "description": record.get("description"),
        "specifications": dict(record.get("specifications") or {}),
        "canonical_specifications": canonical_specs,
        "crawl_time": record.get("crawl_time"),
        "content_hash": record.get("content_hash"),
        "normalized_at": datetime.now(timezone.utc).isoformat(),
    }
    normalized["search_text"] = format_product_text(normalized)
    return normalized
