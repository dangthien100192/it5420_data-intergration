from __future__ import annotations

import argparse
from datetime import datetime, timezone

from _runtime import mongo_connection, read_jsonl, write_jsonl
from integration.candidate_generation import generate_candidate_pairs


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate cross-source candidate pairs")
    parser.add_argument("--input", help="Optional normalized JSONL; default MongoDB normalized_products")
    parser.add_argument("--output")
    parser.add_argument("--min-score", type=float, default=0.18)
    parser.add_argument("--max-pairs-per-record", type=int, default=50)
    parser.add_argument("--replace-unlabeled", action="store_true")
    parser.add_argument("--include-embedding-neighbors", action="store_true")
    parser.add_argument("--embedding-top-k", type=int, default=10)
    parser.add_argument("--embedding-min-cosine", type=float, default=0.72)
    parser.add_argument("--no-mongo-write", action="store_true")
    args = parser.parse_args()

    client = None
    db = None
    if args.input:
        records = read_jsonl(args.input)
    else:
        client, db = mongo_connection()
        records = list(db.normalized_products.find({}, {"_id": 0}))
    if not records:
        raise SystemExit("No normalized products. Run scripts/normalize_products.py first.")

    pairs = generate_candidate_pairs(
        records,
        min_preliminary_score=args.min_score,
        max_pairs_per_record=args.max_pairs_per_record,
        include_embedding_neighbors=args.include_embedding_neighbors,
        embedding_top_k=args.embedding_top_k,
        embedding_min_cosine=args.embedding_min_cosine,
    )
    documents = []
    now = datetime.now(timezone.utc).isoformat()
    for pair in pairs:
        document = pair.as_document()
        document["generated_at"] = now
        documents.append(document)

    if not args.no_mongo_write:
        if db is None:
            client, db = mongo_connection()
        if args.replace_unlabeled:
            db.matching_pairs.delete_many({"label": None})
        for document in documents:
            previous = db.matching_pairs.find_one(
                {"_id": document["_id"]},
                {
                    "label": 1,
                    "label_status": 1,
                    "training_role": 1,
                    "notes": 1,
                    "annotator": 1,
                    "labeled_at": 1,
                },
            )
            if previous:
                for field in (
                    "label",
                    "label_status",
                    "training_role",
                    "notes",
                    "annotator",
                    "labeled_at",
                ):
                    if field in previous:
                        document[field] = previous[field]
            db.matching_pairs.replace_one({"_id": document["_id"]}, document, upsert=True)

    if args.output:
        write_jsonl(args.output, documents)
    print(f"Generated {len(documents)} candidate pairs from {len(records)} normalized products")
    if client is not None:
        client.close()


if __name__ == "__main__":
    main()
