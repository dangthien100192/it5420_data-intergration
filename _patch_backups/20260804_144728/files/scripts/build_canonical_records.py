from __future__ import annotations

import argparse
import os
import uuid

from _runtime import mongo_connection
from integration.fusion import MatchEdge, build_canonical_record, build_clusters


def main() -> None:
    parser = argparse.ArgumentParser(description="Cluster match results and build canonical products")
    parser.add_argument("--threshold", type=float, default=float(os.getenv("MATCH_THRESHOLD", "0.85")))
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()

    client, db = mongo_connection()
    normalized_records = list(db.normalized_products.find({}, {"_id": 0}))
    if not normalized_records:
        raise SystemExit("No normalized products. Run normalize_products.py first.")
    by_ref = {row["record_ref"]: row for row in normalized_records}
    raw_by_ref = {
        f"{row['source']}::{row['source_product_id']}": row
        for row in db.raw_products.find({}, {"_id": 0})
    }
    edges = [
        MatchEdge(
            left=row["left_ref"],
            right=row["right_ref"],
            probability=float(row["probability"]),
            must_not_link=bool(row.get("must_not_link", False)),
            evidence={
                "pair_id": row.get("pair_id"),
                "score_components": row.get("score_components"),
                "contradiction_reasons": row.get("contradiction_reasons"),
            },
        )
        for row in db.match_results.find({}, {"_id": 0})
        if row.get("left_ref") in by_ref and row.get("right_ref") in by_ref
    ]
    clusters = build_clusters(
        by_ref.keys(),
        edges,
        threshold=args.threshold,
        record_sources={ref: row["source"] for ref, row in by_ref.items()},
    )

    if args.replace:
        db.canonical_products.delete_many({})

    edge_by_cluster_pair = {
        frozenset((edge.left, edge.right)): edge for edge in edges
    }
    count = 0
    for cluster in clusters:
        source_records = []
        for ref in cluster:
            merged = {**raw_by_ref.get(ref, {}), **by_ref[ref]}
            source_records.append(merged)
        canonical_id = str(uuid.uuid5(uuid.NAMESPACE_URL, "|".join(sorted(cluster))))
        evidence = []
        for index, left in enumerate(cluster):
            for right in cluster[index + 1 :]:
                edge = edge_by_cluster_pair.get(frozenset((left, right)))
                if edge:
                    evidence.append(
                        {
                            "left_ref": edge.left,
                            "right_ref": edge.right,
                            "probability": edge.probability,
                            "evidence": edge.evidence,
                        }
                    )
        canonical = build_canonical_record(source_records, canonical_id, match_evidence=evidence)
        db.canonical_products.replace_one({"_id": canonical_id}, canonical, upsert=True)
        count += 1

    print(f"Built {count} canonical products from {len(normalized_records)} source records")
    client.close()


if __name__ == "__main__":
    main()
