from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from _runtime import mongo_connection, read_jsonl
from product_crawler.utils.product_page import non_product_reasons


def validate(records):
    issues = []
    source_counts = Counter()
    refs = set()
    duplicates = []
    for record in records:
        source = record.get("source") or "unknown"
        source_counts[source] += 1
        ref = f"{source}::{record.get('source_product_id')}"
        if ref in refs:
            duplicates.append(ref)
        refs.add(ref)
        for field in ("source", "source_product_id", "title", "url"):
            if not record.get(field):
                issues.append({"ref": ref, "field": field, "issue": "missing"})
        price = record.get("price")
        original = record.get("original_price")
        if price is not None and (not isinstance(price, (int, float)) or price < 10_000 or price > 1_000_000_000):
            issues.append({"ref": ref, "field": "price", "issue": "out_of_range", "value": price})
        if original is not None and price is not None and original <= price:
            issues.append({"ref": ref, "field": "original_price", "issue": "not_above_current", "value": original})
        bad_colors = [value for value in record.get("colors") or [] if any(token in str(value).lower() for token in ("giao hàng", "nhận tại", "cửa hàng"))]
        if bad_colors:
            issues.append({"ref": ref, "field": "colors", "issue": "ui_text", "value": bad_colors})
        bad_images = [value for value in record.get("images") or [] if any(token in str(value).lower() for token in ("/comment/", "avatar", "logo_support"))]
        if bad_images:
            issues.append({"ref": ref, "field": "images", "issue": "non_product_image", "value": bad_images[:3]})
        page_reasons = non_product_reasons(record)
        if page_reasons:
            issues.append({"ref": ref, "field": "record", "issue": "non_product_page", "value": page_reasons})
    return {
        "record_count": len(records),
        "source_counts": dict(source_counts),
        "duplicate_refs": duplicates,
        "issue_count": len(issues),
        "issues": issues,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", action="append", help="Crawler JSONL; repeatable. Default MongoDB")
    parser.add_argument("--output", default="output/pilot_quality_report.json")
    parser.add_argument("--fail-on-issues", action="store_true")
    args = parser.parse_args()

    if args.input:
        records = [record for path in args.input for record in read_jsonl(path)]
        client = None
    else:
        client, db = mongo_connection()
        records = list(db.raw_products.find({}, {"_id": 0}))
    report = validate(records)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "issues"}, ensure_ascii=False, indent=2))
    print(f"Report: {output}")
    if client is not None:
        client.close()
    if args.fail_on_issues and report["issue_count"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
