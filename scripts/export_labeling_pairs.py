from __future__ import annotations

import argparse

from _runtime import mongo_connection
from integration.labeling import export_pairs_csv


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/labeling/matching_pairs_to_label.csv")
    parser.add_argument("--status", choices=["all", "unlabeled", "labeled"], default="unlabeled")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    client, db = mongo_connection()
    query = {}
    if args.status == "unlabeled":
        query = {"label": None}
    elif args.status == "labeled":
        query = {"label": {"$in": [0, 1]}}
    cursor = db.matching_pairs.find(query, {"_id": 0}).sort("preliminary_score", -1)
    if args.limit:
        cursor = cursor.limit(args.limit)
    count = export_pairs_csv(cursor, args.output)
    client.close()
    print(f"Exported {count} pairs to {args.output}")


if __name__ == "__main__":
    main()
