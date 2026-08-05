from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(script: str, *arguments: str) -> None:
    command = [sys.executable, str(ROOT / "scripts" / script), *arguments]
    print("\n>", " ".join(command))
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run post-crawl integration pipeline")
    parser.add_argument("--threshold", default="0.85")
    parser.add_argument("--baseline-model")
    parser.add_argument("--phobert-model")
    parser.add_argument("--replace", action="store_true")
    parser.add_argument("--skip-quality", action="store_true")
    parser.add_argument(
        "--clean-non-products",
        action="store_true",
        help="Archive/delete detected listing/category pages before normalization",
    )
    args = parser.parse_args()

    if args.clean_non_products:
        run("remove_non_product_records.py", "--apply")
    if not args.skip_quality:
        run("validate_pilot_data.py")
    normalize_args = ["--replace"] if args.replace else []
    run("normalize_products.py", *normalize_args)
    candidate_args = ["--replace-unlabeled"] if args.replace else []
    run("generate_matching_pairs.py", *candidate_args)
    score_args = ["--threshold", args.threshold]
    if args.replace:
        score_args.append("--replace")
    if args.baseline_model:
        score_args += ["--baseline-model", args.baseline_model]
    if args.phobert_model:
        score_args += ["--phobert-model", args.phobert_model]
    run("score_matching_pairs.py", *score_args)
    canonical_args = ["--threshold", args.threshold]
    if args.replace:
        canonical_args.append("--replace")
    run("build_canonical_records.py", *canonical_args)
    run("pipeline_status.py")


if __name__ == "__main__":
    main()
