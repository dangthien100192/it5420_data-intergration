from __future__ import annotations

import argparse
import os

from _runtime import mongo_connection
from integration.phobert.encode_products import PhoBERTEncoder


def main() -> None:
    parser = argparse.ArgumentParser(description="Encode normalized products with PhoBERT bi-encoder")
    parser.add_argument("--model", default=os.getenv("PHOBERT_MODEL", "vinai/phobert-base-v2"))
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--only-missing", action="store_true")
    args = parser.parse_args()

    client, db = mongo_connection()
    query = {"embedding": {"$exists": False}} if args.only_missing else {}
    cursor = db.normalized_products.find(query, {"_id": 0})
    if args.limit:
        cursor = cursor.limit(args.limit)
    records = list(cursor)
    if not records:
        print("No normalized products to encode")
        client.close()
        return

    encoder = PhoBERTEncoder(args.model)
    embeddings = encoder.encode(records, batch_size=args.batch_size)
    for record, embedding in zip(records, embeddings):
        db.normalized_products.update_one(
            {"record_ref": record["record_ref"]},
            {"$set": {"embedding": embedding, "embedding_model": args.model}},
        )
    client.close()
    print(f"Encoded {len(records)} normalized products using {args.model}")


if __name__ == "__main__":
    main()
