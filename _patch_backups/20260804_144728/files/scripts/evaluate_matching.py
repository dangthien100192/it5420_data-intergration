from __future__ import annotations

import argparse
import json
from pathlib import Path

from _runtime import mongo_connection
from integration.evaluation import classification_metrics


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="output/matching_evaluation.json")
    args = parser.parse_args()

    client, db = mongo_connection()
    truth = {row["pair_id"]: int(row["label"]) for row in db.matching_pairs.find({"label": {"$in": [0, 1]}}, {"pair_id": 1, "label": 1})}
    rows = []
    for result in db.match_results.find({"pair_id": {"$in": list(truth)}}, {"pair_id": 1, "predicted_label": 1}):
        rows.append((truth[result["pair_id"]], int(result["predicted_label"])))
    metrics = classification_metrics(rows)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    client.close()
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"Saved: {output}")


if __name__ == "__main__":
    main()
