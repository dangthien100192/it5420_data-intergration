from __future__ import annotations

import argparse
import os
from datetime import datetime, timezone
from pathlib import Path

from _runtime import mongo_connection
from integration.modeling import BaselineModel, PhoBERTCrossEncoder, score_pair


def main() -> None:
    parser = argparse.ArgumentParser(description="Score candidate pairs with rules, XGBoost and optional PhoBERT")
    parser.add_argument("--baseline-model", default=os.getenv("BASELINE_MODEL_PATH"))
    parser.add_argument("--phobert-model", default=os.getenv("PHOBERT_CROSS_ENCODER_PATH"))
    parser.add_argument("--threshold", type=float, default=float(os.getenv("MATCH_THRESHOLD", "0.85")))
    parser.add_argument("--only-unscored", action="store_true")
    parser.add_argument("--replace", action="store_true", help="Delete existing match_results before scoring")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    baseline = None
    if args.baseline_model and Path(args.baseline_model).exists():
        baseline = BaselineModel(args.baseline_model)
    cross_encoder = None
    if args.phobert_model and Path(args.phobert_model).exists():
        cross_encoder = PhoBERTCrossEncoder(args.phobert_model)

    client, db = mongo_connection()
    if args.replace:
        db.match_results.delete_many({})
    query = {}
    if args.only_unscored:
        scored_ids = db.match_results.distinct("pair_id")
        query = {"pair_id": {"$nin": scored_ids}}
    cursor = db.matching_pairs.find(query, {"_id": 0})
    if args.limit:
        cursor = cursor.limit(args.limit)

    count = 0
    for pair in cursor:
        result = score_pair(
            pair,
            baseline=baseline,
            cross_encoder=cross_encoder,
            threshold=args.threshold,
        )
        document = {
            "_id": pair["pair_id"],
            "pair_id": pair["pair_id"],
            "left_ref": pair["left_ref"],
            "right_ref": pair["right_ref"],
            "features": pair.get("features"),
            "blocking_reasons": pair.get("blocking_reasons"),
            "scored_at": datetime.now(timezone.utc).isoformat(),
            **result.as_document(),
        }
        db.match_results.replace_one({"_id": document["_id"]}, document, upsert=True)
        count += 1
    client.close()
    components = ["rule"] + (["baseline"] if baseline else []) + (["phobert"] if cross_encoder else [])
    print(f"Scored {count} pairs using: {', '.join(components)}")


if __name__ == "__main__":
    main()
