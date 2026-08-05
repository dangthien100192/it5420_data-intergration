from __future__ import annotations

import argparse
from pathlib import Path

from _runtime import mongo_connection, read_jsonl, write_jsonl
from integration.records import normalize_product_document


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize raw products for matching")
    parser.add_argument("--input", help="Optional crawler JSONL. Default reads MongoDB raw_products")
    parser.add_argument("--output", help="Optional normalized JSONL output")
    parser.add_argument("--source", action="append", help="Filter source; repeatable")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--replace", action="store_true", help="Delete normalized_products before upsert")
    parser.add_argument("--no-mongo-write", action="store_true")
    args = parser.parse_args()

    client = None
    db = None
    if args.input:
        records = read_jsonl(args.input)
    else:
        client, db = mongo_connection()
        query = {"source": {"$in": args.source}} if args.source else {}
        cursor = db.raw_products.find(query, {"_id": 0})
        if args.limit:
            cursor = cursor.limit(args.limit)
        records = list(cursor)

    if args.source:
        records = [record for record in records if record.get("source") in set(args.source)]
    if args.limit:
        records = records[: args.limit]

    normalized = []
    errors = []
    for record in records:
        try:
            normalized.append(normalize_product_document(record))
        except (ValueError, TypeError) as exc:
            errors.append({"source": record.get("source"), "source_product_id": record.get("source_product_id"), "error": str(exc)})

    if not args.no_mongo_write:
        if db is None:
            client, db = mongo_connection()
        if args.replace:
            db.normalized_products.delete_many({})
        for row in normalized:
            db.normalized_products.replace_one({"_id": row["_id"]}, row, upsert=True)

    if args.output:
        write_jsonl(args.output, normalized)
    print(f"Normalized: {len(normalized)}; errors: {len(errors)}")
    for error in errors[:10]:
        print(f"[WARN] {error}")
    if client is not None:
        client.close()


if __name__ == "__main__":
    main()
