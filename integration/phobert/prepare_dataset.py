from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Any, Iterable

from integration.records import format_product_text


def pair_to_cross_encoder_row(pair: dict[str, Any]) -> dict[str, Any] | None:
    label = pair.get("label")
    if label not in (0, 1):
        return None
    return {
        "pair_id": pair.get("pair_id") or pair.get("_id"),
        "text_a": format_product_text(pair.get("left") or {}),
        "text_b": format_product_text(pair.get("right") or {}),
        "label": int(label),
        "group": pair.get("left_ref") or pair.get("pair_id"),
    }


def write_cross_encoder_csv(pairs: Iterable[dict[str, Any]], output: str | Path) -> int:
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", newline="", encoding="utf-8-sig") as target:
        writer = csv.DictWriter(target, fieldnames=["pair_id", "text_a", "text_b", "label", "group"])
        writer.writeheader()
        for pair in pairs:
            row = pair_to_cross_encoder_row(pair)
            if row is None:
                continue
            writer.writerow(row)
            count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Labeling CSV with left/right fields")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    rows = []
    with Path(args.input).open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            try:
                label = int(row["label"])
            except (ValueError, TypeError, KeyError):
                continue
            rows.append(
                {
                    "pair_id": row.get("pair_id"),
                    "left_ref": row.get("left_ref"),
                    "left": {
                        "title": row.get("left_title"),
                        "brand": row.get("left_brand"),
                        "model": row.get("left_model"),
                        "storage_gb": row.get("left_storage_gb"),
                        "ram_gb": row.get("left_ram_gb"),
                    },
                    "right": {
                        "title": row.get("right_title"),
                        "brand": row.get("right_brand"),
                        "model": row.get("right_model"),
                        "storage_gb": row.get("right_storage_gb"),
                        "ram_gb": row.get("right_ram_gb"),
                    },
                    "label": label,
                }
            )
    count = write_cross_encoder_csv(rows, args.output)
    print(f"Wrote {count} labeled PhoBERT pairs to {args.output}")


if __name__ == "__main__":
    main()
