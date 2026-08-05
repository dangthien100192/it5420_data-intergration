from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Iterable

LABEL_MAP = {
    "1": 1,
    "match": 1,
    "matched": 1,
    "same": 1,
    "true": 1,
    "yes": 1,
    "0": 0,
    "non_match": 0,
    "non-match": 0,
    "different": 0,
    "false": 0,
    "no": 0,
    "": None,
    "unlabeled": None,
    "uncertain": None,
    "skip": None,
}

EXPORT_FIELDS = [
    "pair_id",
    "left_ref",
    "right_ref",
    "left_title",
    "right_title",
    "left_brand",
    "right_brand",
    "left_model",
    "right_model",
    "left_storage_gb",
    "right_storage_gb",
    "left_ram_gb",
    "right_ram_gb",
    "left_price",
    "right_price",
    "preliminary_score",
    "rule_probability",
    "must_not_link",
    "contradiction_reasons",
    "hard_negative_candidate",
    "label",
    "notes",
]


def parse_label(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        if int(value) in (0, 1):
            return int(value)
        raise ValueError(f"Unsupported numeric label: {value}")
    key = str(value).strip().lower()
    if key not in LABEL_MAP:
        raise ValueError(f"Unsupported label: {value!r}")
    return LABEL_MAP[key]


def pair_to_row(pair: dict[str, Any]) -> dict[str, Any]:
    left, right = pair.get("left") or {}, pair.get("right") or {}
    return {
        "pair_id": pair.get("pair_id") or pair.get("_id"),
        "left_ref": pair.get("left_ref"),
        "right_ref": pair.get("right_ref"),
        "left_title": left.get("title"),
        "right_title": right.get("title"),
        "left_brand": left.get("brand"),
        "right_brand": right.get("brand"),
        "left_model": left.get("model"),
        "right_model": right.get("model"),
        "left_storage_gb": left.get("storage_gb"),
        "right_storage_gb": right.get("storage_gb"),
        "left_ram_gb": left.get("ram_gb"),
        "right_ram_gb": right.get("ram_gb"),
        "left_price": left.get("price"),
        "right_price": right.get("price"),
        "preliminary_score": pair.get("preliminary_score"),
        "rule_probability": pair.get("rule_probability"),
        "must_not_link": pair.get("must_not_link", False),
        "contradiction_reasons": ",".join(pair.get("contradiction_reasons") or []),
        "hard_negative_candidate": pair.get("hard_negative_candidate", False),
        "label": "" if pair.get("label") is None else pair.get("label"),
        "notes": pair.get("notes") or "",
    }


def export_pairs_csv(pairs: Iterable[dict[str, Any]], output_path: str | Path) -> int:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", newline="", encoding="utf-8-sig") as target:
        writer = csv.DictWriter(target, fieldnames=EXPORT_FIELDS)
        writer.writeheader()
        for pair in pairs:
            writer.writerow(pair_to_row(pair))
            count += 1
    return count


def read_label_csv(path: str | Path) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    with Path(path).open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            pair_id = (row.get("pair_id") or "").strip()
            if not pair_id:
                continue
            result.append(
                {
                    "pair_id": pair_id,
                    "label": parse_label(row.get("label")),
                    "notes": (row.get("notes") or "").strip(),
                }
            )
    return result
