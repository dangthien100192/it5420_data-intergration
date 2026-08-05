import os
import sys
from typing import Any

from dotenv import load_dotenv
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.collection import Collection
from pymongo.errors import PyMongoError


IndexKeys = list[tuple[str, int]]


def ensure_index(
    collection: Collection,
    keys: IndexKeys,
    *,
    unique: bool = False,
) -> str:
    """Reuse an index with the same key pattern, regardless of its name."""
    expected = list(keys)
    for existing in collection.list_indexes():
        if list(existing["key"].items()) != expected:
            continue

        existing_unique = bool(existing.get("unique", False))
        if existing_unique != unique:
            raise RuntimeError(
                f"Collection '{collection.name}' already has index "
                f"'{existing['name']}' with unique={existing_unique}; "
                f"expected unique={unique}."
            )

        print(
            f"[SKIP] {collection.name}: {existing['name']} "
            f"keys={expected}, unique={unique}"
        )
        return existing["name"]

    created = collection.create_index(expected, unique=unique)
    print(
        f"[OK] {collection.name}: created {created} "
        f"keys={expected}, unique={unique}"
    )
    return created


def initialize_indexes() -> None:
    load_dotenv()

    mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    mongo_db = os.getenv("MONGO_DB", "product_integration")
    connect_timeout_ms = int(os.getenv("MONGO_CONNECT_TIMEOUT_MS", "5000"))
    server_selection_timeout_ms = int(
        os.getenv("MONGO_SERVER_SELECTION_TIMEOUT_MS", "5000")
    )

    client: MongoClient | None = None
    try:
        client = MongoClient(
            mongo_uri,
            connectTimeoutMS=connect_timeout_ms,
            serverSelectionTimeoutMS=server_selection_timeout_ms,
            appname="product-integration-index-init",
        )
        client.admin.command("ping")
        db = client[mongo_db]

        ensure_index(
            db.raw_products,
            [("source", ASCENDING), ("source_product_id", ASCENDING)],
            unique=True,
        )
        ensure_index(db.raw_products, [("last_seen_at", DESCENDING)])
        ensure_index(
            db.raw_products,
            [("brand", ASCENDING), ("category", ASCENDING)],
        )
        ensure_index(
            db.product_price_history,
            [
                ("source", ASCENDING),
                ("source_product_id", ASCENDING),
                ("crawl_time", DESCENDING),
            ],
        )
        ensure_index(db.crawl_errors, [("crawl_time", DESCENDING)])
        ensure_index(
            db.integrated_facts,
            [("source", ASCENDING), ("source_product_id", ASCENDING)],
            unique=True,
        )
        ensure_index(
            db.integrated_facts,
            [
                ("entities.Product.brand.value", ASCENDING),
                ("entities.Product.category.value", ASCENDING),
            ],
        )
        ensure_index(
            db.canonical_products,
            [("brand", ASCENDING), ("category", ASCENDING)],
        )
        ensure_index(db.matching_pairs, [("label", ASCENDING)])
        ensure_index(db.matching_pairs, [("training_role", ASCENDING)])
        ensure_index(db.matching_pairs, [("pair_id", ASCENDING)])
        ensure_index(db.matching_pairs, [("label_status", ASCENDING), ("preliminary_score", DESCENDING)])
        ensure_index(
            db.normalized_products,
            [("source", ASCENDING), ("source_product_id", ASCENDING)],
            unique=True,
        )
        ensure_index(
            db.normalized_products,
            [("normalized_brand", ASCENDING), ("normalized_category", ASCENDING)],
        )
        ensure_index(db.normalized_products, [("normalized_model", ASCENDING)])
        ensure_index(db.match_results, [("pair_id", ASCENDING)])
        ensure_index(db.match_results, [("predicted_label", ASCENDING), ("probability", DESCENDING)])
        ensure_index(db.canonical_products, [("source_records", ASCENDING)])
        ensure_index(db.rejected_products, [("record_ref", ASCENDING), ("rejected_at", DESCENDING)])

        print(f"MongoDB indexes initialized for database '{mongo_db}'")
    except (PyMongoError, RuntimeError, ValueError) as exc:
        print(f"[ERROR] MongoDB index initialization failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    initialize_indexes()
