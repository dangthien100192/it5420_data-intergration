from __future__ import annotations

import argparse
import os

from _runtime import mongo_connection
from integration.phobert.ner_inference import PhoBERTEntityExtractor, apply_entities
from integration.records import format_product_text


def main() -> None:
    parser = argparse.ArgumentParser(description="Enrich normalized products with PhoBERT NER")
    parser.add_argument("--model", default=os.getenv("PHOBERT_TOKEN_CLASSIFIER_PATH"))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--only-missing", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if not args.model:
        raise SystemExit("Specify --model or PHOBERT_TOKEN_CLASSIFIER_PATH")

    extractor = PhoBERTEntityExtractor(args.model)
    client, db = mongo_connection()
    query = {"phobert_entities": {"$exists": False}} if args.only_missing else {}
    cursor = db.normalized_products.find(query, {"_id": 0})
    if args.limit:
        cursor = cursor.limit(args.limit)
    count = 0
    for record in cursor:
        entities = extractor.extract(record.get("title") or "")
        enriched = apply_entities(record, entities, overwrite=args.overwrite)
        enriched["search_text"] = format_product_text(enriched)
        db.normalized_products.replace_one({"record_ref": record["record_ref"]}, enriched, upsert=True)
        count += 1
    client.close()
    print(f"Enriched {count} normalized products using {args.model}")


if __name__ == "__main__":
    main()
