from __future__ import annotations

import argparse
from datetime import datetime, timezone

from _runtime import mongo_connection
from integration.labeling import read_label_csv


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--annotator", default="manual")
    args = parser.parse_args()

    rows = read_label_csv(args.input)
    client, db = mongo_connection()
    updated = skipped = 0
    for row in rows:
        if row["label"] is None:
            skipped += 1
            continue
        result = db.matching_pairs.update_one(
            {"pair_id": row["pair_id"]},
            {
                "$set": {
                    "label": row["label"],
                    "label_status": "LABELED",
                    "notes": row["notes"],
                    "annotator": args.annotator,
                    "labeled_at": datetime.now(timezone.utc).isoformat(),
                }
            },
        )
        updated += result.modified_count
    client.close()
    print(f"Updated labels: {updated}; skipped/uncertain: {skipped}")


if __name__ == "__main__":
    main()
