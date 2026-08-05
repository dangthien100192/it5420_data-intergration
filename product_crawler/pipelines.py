import gzip
import json
import re
import logging
from pathlib import Path
from typing import Any

from itemadapter import ItemAdapter
from scrapy.exceptions import DropItem

from product_crawler.elasticsearch_schema import build_search_document, index_definition
from product_crawler.utils.text import clean_text, normalize_url, parse_price, stable_hash, unique
from product_crawler.utils.product_page import non_product_reasons


class CleanProductPipeline:
    CURRENT_PRICE_LOCAL_FIELDS = {
        "price",
        "sale_price",
        "special_price",
        "price_online",
        "current_price",
    }
    ORIGINAL_PRICE_LOCAL_FIELDS = {
        "original_price",
        "list_price",
        "regular_price",
        "price_market",
        "old_price",
    }

    def process_item(self, item):
        adapter = ItemAdapter(item)
        if adapter.get("record_type") == "crawl_error":
            return item

        for field in (
            "source",
            "source_product_id",
            "title",
            "category",
            "brand",
            "currency",
            "availability",
            "description",
        ):
            if field in adapter:
                adapter[field] = clean_text(adapter.get(field))

        adapter["price"] = parse_price(adapter.get("price"))
        adapter["original_price"] = parse_price(adapter.get("original_price"))
        if (
            adapter.get("price") is not None
            and adapter.get("original_price") is not None
            and adapter["original_price"] <= adapter["price"]
        ):
            adapter["original_price"] = None

        adapter["url"] = normalize_url(adapter.get("url") or "")
        adapter["canonical_url"] = normalize_url(adapter.get("canonical_url") or adapter["url"])

        adapter["images"] = unique(
            normalize_url(x, adapter["url"]) for x in (adapter.get("images") or []) if x
        )
        adapter["colors"] = unique(
            clean_text(x) for x in (adapter.get("colors") or []) if clean_text(x)
        )
        adapter["breadcrumbs"] = unique(
            clean_text(x) for x in (adapter.get("breadcrumbs") or []) if clean_text(x)
        )

        specs = {}
        for key, value in (adapter.get("specifications") or {}).items():
            key = clean_text(key)
            value = clean_text(value)
            if key and value:
                specs[key] = value
        adapter["specifications"] = specs

        # The local record is built in the spider before this pipeline. Keep its
        # price fields synchronized with the validated top-level values so bad
        # source extraction cannot leak into GLAV lineage/integrated facts.
        local = dict(adapter.get("local") or {})
        for key in list(local):
            lowered = key.lower()
            if lowered in self.CURRENT_PRICE_LOCAL_FIELDS:
                local[key] = adapter.get("price")
            elif lowered in self.ORIGINAL_PRICE_LOCAL_FIELDS:
                local[key] = adapter.get("original_price")
        adapter["local"] = local

        if not adapter.get("content_hash"):
            adapter["content_hash"] = stable_hash(
                {
                    "title": adapter.get("title"),
                    "brand": adapter.get("brand"),
                    "price": adapter.get("price"),
                    "description": adapter.get("description"),
                    "specifications": specs,
                }
            )
        return item


class ValidateProductPipeline:
    def process_item(self, item):
        adapter = ItemAdapter(item)
        if adapter.get("record_type") == "crawl_error":
            return item
        missing = [name for name in ("source", "source_product_id", "url", "title") if not adapter.get(name)]
        if missing:
            raise DropItem(f"Missing required fields {missing}: {adapter.get('url')}")
        if len(adapter.get("title") or "") < 3:
            raise DropItem(f"Invalid title: {adapter.get('url')}")
        reasons = non_product_reasons(adapter.asdict())
        if reasons:
            raise DropItem(
                f"Non-product/category page ({', '.join(reasons)}): {adapter.get('url')}"
            )
        return item


class HtmlSnapshotPipeline:
    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            enabled=crawler.settings.getbool("SAVE_HTML_SNAPSHOTS"),
            directory=crawler.settings.get("SNAPSHOT_DIR"),
        )

    def __init__(self, enabled: bool, directory: str):
        self.enabled = enabled
        self.directory = Path(directory)

    def process_item(self, item):
        adapter = ItemAdapter(item)
        raw_html = adapter.get("raw_html")
        if not self.enabled or not raw_html or adapter.get("record_type") == "crawl_error":
            adapter.pop("raw_html", None)
            return item
        source = adapter.get("source") or "unknown"
        product_id = re.sub(r"[^a-zA-Z0-9_.-]", "_", adapter.get("source_product_id") or "unknown")
        path = self.directory / source / f"{product_id}.html.gz"
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as fp:
            fp.write(raw_html)
        adapter["raw_html_path"] = str(path)
        adapter.pop("raw_html", None)
        return item


INT64_MIN = -(2**63)
INT64_MAX = 2**63 - 1


def sanitize_bson_value(value: Any, path: str = "") -> Any:
    """Make documents BSON-safe without silently keeping invalid huge prices."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, int):
        if INT64_MIN <= value <= INT64_MAX:
            return value
        return None if "price" in path.lower() else str(value)
    if isinstance(value, dict):
        return {
            key: sanitize_bson_value(child, f"{path}.{key}" if path else key)
            for key, child in value.items()
        }
    if isinstance(value, list):
        return [sanitize_bson_value(child, path) for child in value]
    if isinstance(value, tuple):
        return [sanitize_bson_value(child, path) for child in value]
    return value


def ensure_mongo_index(collection, keys, *, unique: bool = False) -> str:
    """Reuse an existing key pattern even when its index name differs."""
    expected = list(keys)
    for existing in collection.list_indexes():
        if list(existing["key"].items()) != expected:
            continue
        existing_unique = bool(existing.get("unique", False))
        if existing_unique != unique:
            raise RuntimeError(
                f"Index {existing['name']} on {collection.name} has "
                f"unique={existing_unique}, expected unique={unique}"
            )
        return existing["name"]
    return collection.create_index(expected, unique=unique)


class MongoPipeline:
    logger = logging.getLogger(__name__)

    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            enabled=crawler.settings.getbool("ENABLE_MONGO"),
            uri=crawler.settings.get("MONGO_URI"),
            database=crawler.settings.get("MONGO_DB"),
            fail_on_error=crawler.settings.getbool("MONGO_FAIL_ON_ERROR", True),
            connect_timeout_ms=crawler.settings.getint("MONGO_CONNECT_TIMEOUT_MS", 5000),
            server_selection_timeout_ms=crawler.settings.getint(
                "MONGO_SERVER_SELECTION_TIMEOUT_MS", 5000
            ),
        )

    def __init__(
        self,
        enabled: bool,
        uri: str,
        database: str,
        fail_on_error: bool,
        connect_timeout_ms: int,
        server_selection_timeout_ms: int,
    ):
        self.enabled = enabled
        self.uri = uri
        self.database_name = database
        self.fail_on_error = fail_on_error
        self.connect_timeout_ms = connect_timeout_ms
        self.server_selection_timeout_ms = server_selection_timeout_ms
        self.client = None

    def open_spider(self):
        if not self.enabled:
            return
        from pymongo import ASCENDING, DESCENDING, MongoClient
        from pymongo.errors import PyMongoError

        try:
            self.client = MongoClient(
                self.uri,
                connectTimeoutMS=self.connect_timeout_ms,
                serverSelectionTimeoutMS=self.server_selection_timeout_ms,
                appname="product-integration-crawler",
            )
            self.client.admin.command("ping")
            self.db = self.client[self.database_name]
            self.products = self.db["raw_products"]
            self.prices = self.db["product_price_history"]
            self.errors = self.db["crawl_errors"]
            self.integrated = self.db["integrated_facts"]

            ensure_mongo_index(
                self.products,
                [("source", ASCENDING), ("source_product_id", ASCENDING)],
                unique=True,
            )
            ensure_mongo_index(self.products, [("last_seen_at", DESCENDING)])
            ensure_mongo_index(
                self.prices,
                [
                    ("source", ASCENDING),
                    ("source_product_id", ASCENDING),
                    ("crawl_time", DESCENDING),
                ],
            )
            ensure_mongo_index(self.errors, [("crawl_time", DESCENDING)])
            ensure_mongo_index(
                self.integrated,
                [("source", ASCENDING), ("source_product_id", ASCENDING)],
                unique=True,
            )
        except (PyMongoError, RuntimeError) as exc:
            if self.client is not None:
                self.client.close()
            self.client = None
            self.enabled = False
            if self.fail_on_error:
                raise
            self.logger.warning("MongoDB unavailable; pipeline disabled: %s", exc)

    def process_item(self, item):
        if not self.enabled:
            return item
        document = sanitize_bson_value(ItemAdapter(item).asdict())
        if document.get("record_type") == "crawl_error":
            self.errors.insert_one(document)
            return item

        key = {
            "source": document["source"],
            "source_product_id": document["source_product_id"],
        }
        previous = self.products.find_one(key, {"price": 1})
        current_price = parse_price(document.get("price"))
        original_price = parse_price(document.get("original_price"))
        if original_price is not None and current_price is not None and original_price <= current_price:
            original_price = None

        if previous is None or previous.get("price") != current_price:
            self.prices.insert_one(
                {
                    **key,
                    "price": current_price,
                    "original_price": original_price,
                    "currency": document.get("currency"),
                    "url": document.get("url"),
                    "crawl_time": document.get("crawl_time"),
                }
            )

        integrated_fact = document.pop("integrated_fact", None)
        if integrated_fact:
            self.integrated.update_one(key, {"$set": integrated_fact}, upsert=True)

        document["price"] = current_price
        document["original_price"] = original_price
        crawl_time = document.get("crawl_time")
        self.products.update_one(
            key,
            {
                "$set": {**document, "last_seen_at": crawl_time},
                "$setOnInsert": {"first_seen_at": crawl_time},
            },
            upsert=True,
        )
        return item

    def close_spider(self):
        if self.client is not None:
            self.client.close()


class ElasticsearchPipeline:
    logger = logging.getLogger(__name__)

    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            enabled=crawler.settings.getbool("ENABLE_ELASTIC"),
            url=crawler.settings.get("ELASTICSEARCH_URL"),
            index=crawler.settings.get("ELASTICSEARCH_INDEX"),
            fail_on_error=crawler.settings.getbool("ELASTIC_FAIL_ON_ERROR", False),
        )

    def __init__(self, enabled: bool, url: str, index: str, fail_on_error: bool):
        self.enabled = enabled
        self.url = url
        self.index = index
        self.fail_on_error = fail_on_error
        self.client = None

    def open_spider(self):
        if not self.enabled:
            return
        from elasticsearch import Elasticsearch

        self.client = Elasticsearch(self.url, request_timeout=15)
        if not self.client.indices.exists(index=self.index):
            self.client.indices.create(index=self.index, **index_definition())

    def process_item(self, item):
        if not self.enabled:
            return item
        source_document = ItemAdapter(item).asdict()
        if source_document.get("record_type") == "crawl_error":
            return item
        doc_id = f"{source_document['source']}::{source_document['source_product_id']}"
        search_document = build_search_document(source_document)
        try:
            self.client.index(
                index=self.index,
                id=doc_id,
                document=search_document,
            )
        except Exception:
            self.logger.exception(
                "Không ghi được Elasticsearch index=%s id=%s",
                self.index,
                doc_id,
            )
            if self.fail_on_error:
                raise
        return item

    def close_spider(self):
        if self.client is not None:
            self.client.close()


class IntegrationMappingPipeline:
    """Apply executable GAV/GLAV mappings after extraction and before persistence."""

    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            enabled=crawler.settings.getbool("ENABLE_INTEGRATION_MAPPING", True),
            mapping_dir=crawler.settings.get("MAPPING_DIR", "config/mappings"),
        )

    def __init__(self, enabled: bool, mapping_dir: str):
        self.enabled = enabled
        self.mapping_dir = mapping_dir
        self.mapper = None

    def open_spider(self):
        if not self.enabled:
            return
        from integration.mapping import MappingRegistry, SourceToGlobalMapper
        self.mapper = SourceToGlobalMapper(MappingRegistry(self.mapping_dir))

    def process_item(self, item):
        adapter = ItemAdapter(item)
        if not self.enabled or adapter.get("record_type") == "crawl_error":
            return item
        record = adapter.asdict()
        adapter["integrated_fact"] = self.mapper.map_record(record)
        return item
