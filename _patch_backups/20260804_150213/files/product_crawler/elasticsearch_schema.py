"""Elasticsearch search projection and explicit mapping.

MongoDB remains the system of record for raw source records, full GLAV facts,
and attribute-level provenance.  Elasticsearch receives a stable projection
containing only fields used for search/filtering.  This avoids dynamic mapping
conflicts from provenance values whose JSON types legitimately vary.
"""
from __future__ import annotations

from typing import Any, Mapping


DEFAULT_INDEX = "raw-products-v2"


def index_definition() -> dict[str, Any]:
    return {
        "settings": {
            "analysis": {
                "analyzer": {
                    "vi_folded": {
                        "tokenizer": "standard",
                        "filter": ["lowercase", "asciifolding"],
                    }
                }
            }
        },
        "mappings": {
            "dynamic": "strict",
            "properties": {
                "source": {"type": "keyword"},
                "source_product_id": {"type": "keyword"},
                "title": {
                    "type": "text",
                    "analyzer": "vi_folded",
                    "fields": {
                        "keyword": {"type": "keyword", "ignore_above": 512}
                    },
                },
                "brand": {"type": "keyword"},
                "category": {"type": "keyword"},
                "description": {"type": "text", "analyzer": "vi_folded"},
                # Source-specific technical keys are not known beforehand.
                # flattened stores all leaves as keyword-like values without
                # generating one mapping field per source key.
                "specifications": {"type": "flattened"},
                "price": {"type": "long"},
                "original_price": {"type": "long"},
                "currency": {"type": "keyword"},
                "availability": {"type": "keyword"},
                "colors": {"type": "keyword", "ignore_above": 256},
                "images": {"type": "keyword", "index": False},
                "breadcrumbs": {"type": "keyword", "ignore_above": 512},
                "url": {"type": "keyword", "index": False},
                "canonical_url": {"type": "keyword", "index": False},
                "crawl_time": {"type": "date"},
                "content_hash": {"type": "keyword"},
                "extraction_method": {"type": "keyword"},
                "schema_version": {"type": "keyword"},
                "local_schema_name": {"type": "keyword"},
                "wrapper_version": {"type": "keyword"},
                "integration": {
                    "properties": {
                        "global_schema": {"type": "keyword"},
                        "mapping_strategy": {"type": "keyword"},
                        "mapping_version": {"type": "keyword"},
                        "source_record_ref": {"type": "keyword"},
                        "lineage_count": {"type": "integer"},
                        "applied_tgds": {"type": "keyword"},
                    }
                },
                "embedding": {
                    "type": "dense_vector",
                    "dims": 768,
                    "index": True,
                    "similarity": "cosine",
                },
            },
        },
    }


def _copy_if_present(target: dict[str, Any], source: Mapping[str, Any], key: str) -> None:
    value = source.get(key)
    if value is not None:
        target[key] = value


def build_search_document(source_document: Mapping[str, Any]) -> dict[str, Any]:
    """Return a type-stable Elasticsearch projection.

    Full ``local``, ``integrated_fact``, ``field_provenance`` and lineage raw
    values intentionally stay in MongoDB.  Elasticsearch only gets the fields
    needed for BM25, filtering, candidate generation and source tracing.
    """
    document: dict[str, Any] = {}
    for key in (
        "source",
        "source_product_id",
        "title",
        "brand",
        "category",
        "description",
        "specifications",
        "price",
        "original_price",
        "currency",
        "availability",
        "colors",
        "images",
        "breadcrumbs",
        "url",
        "canonical_url",
        "crawl_time",
        "content_hash",
        "extraction_method",
        "schema_version",
        "local_schema_name",
        "wrapper_version",
        "embedding",
    ):
        _copy_if_present(document, source_document, key)

    integrated = source_document.get("integrated_fact") or {}
    if isinstance(integrated, Mapping):
        integration: dict[str, Any] = {}
        for key in (
            "global_schema",
            "mapping_strategy",
            "mapping_version",
            "source_record_ref",
            "applied_tgds",
        ):
            _copy_if_present(integration, integrated, key)
        lineage = integrated.get("lineage") or []
        if isinstance(lineage, list):
            integration["lineage_count"] = len(lineage)
        if integration:
            document["integration"] = integration

    return document
