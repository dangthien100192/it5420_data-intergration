from __future__ import annotations

import argparse
from datetime import datetime, timezone

from _runtime import mongo_connection
from product_crawler.utils.product_page import non_product_reasons


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Detect and optionally remove category/listing pages stored as products"
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Archive and delete detected records. Without this flag, only report them.",
    )
    parser.add_argument(
        "--source",
        action="append",
        help="Limit detection to source; repeatable. Default scans all sources.",
    )
    args = parser.parse_args()

    client, db = mongo_connection()
    query = {"source": {"$in": args.source}} if args.source else {}
    candidates = []
    for record in db.raw_products.find(query):
        reasons = non_product_reasons(record)
        if reasons:
            ref = f"{record.get('source')}::{record.get('source_product_id')}"
            candidates.append((ref, record, reasons))

    print(f"Detected non-product records: {len(candidates)}")
    for ref, record, reasons in candidates:
        print(f"- {ref}: {', '.join(reasons)} | {record.get('title')}")

    if not args.apply:
        print("Dry run only. Re-run with --apply to archive and delete these records.")
        client.close()
        return

    removed_at = datetime.now(timezone.utc).isoformat()
    refs = [ref for ref, _, _ in candidates]
    pair_ids = []
    if refs:
        pair_ids = db.matching_pairs.distinct(
            "pair_id",
            {"$or": [{"left_ref": {"$in": refs}}, {"right_ref": {"$in": refs}}]},
        )

    for ref, record, reasons in candidates:
        archive = dict(record)
        archive["_id"] = f"{ref}::{removed_at}"
        archive["record_ref"] = ref
        archive["rejection_reasons"] = reasons
        archive["rejected_at"] = removed_at
        db.rejected_products.replace_one({"_id": archive["_id"]}, archive, upsert=True)

    if refs:
        sources_and_ids = [
            {"source": ref.split("::", 1)[0], "source_product_id": ref.split("::", 1)[1]}
            for ref in refs
        ]
        raw_result = db.raw_products.delete_many({"$or": sources_and_ids})
        integrated_result = db.integrated_facts.delete_many({"$or": sources_and_ids})
        normalized_result = db.normalized_products.delete_many({"_id": {"$in": refs}})
        pair_result = db.matching_pairs.delete_many(
            {"$or": [{"left_ref": {"$in": refs}}, {"right_ref": {"$in": refs}}]}
        )
        score_result = db.match_results.delete_many({"pair_id": {"$in": pair_ids}}) if pair_ids else None
        canonical_result = db.canonical_products.delete_many({"source_records": {"$in": refs}})

        print(f"Archived: {len(candidates)}")
        print(f"Deleted raw_products: {raw_result.deleted_count}")
        print(f"Deleted integrated_facts: {integrated_result.deleted_count}")
        print(f"Deleted normalized_products: {normalized_result.deleted_count}")
        print(f"Deleted matching_pairs: {pair_result.deleted_count}")
        print(f"Deleted match_results: {score_result.deleted_count if score_result else 0}")
        print(f"Deleted canonical_products: {canonical_result.deleted_count}")
    client.close()


if __name__ == "__main__":
    main()
