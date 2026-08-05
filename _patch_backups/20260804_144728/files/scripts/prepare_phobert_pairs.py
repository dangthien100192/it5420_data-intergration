from __future__ import annotations

import argparse

from _runtime import mongo_connection
from integration.phobert.prepare_dataset import write_cross_encoder_csv


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/training/phobert_pairs.csv")
    args = parser.parse_args()
    client, db = mongo_connection()
    pairs = db.matching_pairs.find({"label": {"$in": [0, 1]}}, {"_id": 0})
    count = write_cross_encoder_csv(pairs, args.output)
    client.close()
    print(f"Prepared {count} PhoBERT pairs at {args.output}")


if __name__ == "__main__":
    main()
