from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import classification_report
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from xgboost import XGBClassifier

from integration.features import FEATURE_NAMES, ProductRecord, pair_features


def _value(row: pd.Series, *names: str):
    for name in names:
        if name in row and pd.notna(row[name]):
            return row[name]
    return None


def to_record(row: pd.Series, suffix: str) -> ProductRecord:
    side = "left" if suffix in {"a", "left"} else "right"
    return ProductRecord(
        title=str(_value(row, f"text_{suffix}", f"{side}_title") or ""),
        brand=_value(row, f"brand_{suffix}", f"{side}_brand"),
        model=_value(row, f"model_{suffix}", f"{side}_model"),
        storage=_value(row, f"storage_{suffix}", f"{side}_storage_gb"),
        ram=_value(row, f"ram_{suffix}", f"{side}_ram_gb"),
        category=_value(row, f"category_{suffix}", f"{side}_category"),
        price=_value(row, f"price_{suffix}", f"{side}_price"),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Train XGBoost product matching baseline")
    parser.add_argument("--input", required=True, help="Labeled CSV exported by export_labeling_pairs.py")
    parser.add_argument("--output", required=True)
    parser.add_argument("--metrics-output")
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    frame = pd.read_csv(args.input)
    frame = frame[frame["label"].notna()].copy()
    frame["label"] = frame["label"].astype(int)
    if len(frame) < 6:
        raise SystemExit("Need at least 6 labeled pairs to train a baseline model")
    if frame["label"].nunique() < 2:
        raise SystemExit("Training data must contain both MATCH (1) and NON_MATCH (0)")

    left_suffix = "a" if "text_a" in frame.columns else "left"
    right_suffix = "b" if "text_b" in frame.columns else "right"
    feature_rows = [pair_features(to_record(row, left_suffix), to_record(row, right_suffix)) for _, row in frame.iterrows()]
    x = pd.DataFrame(feature_rows, columns=FEATURE_NAMES)
    y = frame["label"]

    groups = frame.get("group")
    if groups is None:
        groups = frame.get("left_ref", frame.iloc[:, 0].astype(str))

    if pd.Series(groups).nunique() >= 4:
        splitter = GroupShuffleSplit(n_splits=1, test_size=args.test_size, random_state=args.seed)
        train_idx, test_idx = next(splitter.split(x, y, groups=groups))
        if y.iloc[list(train_idx)].nunique() < 2 or y.iloc[list(test_idx)].nunique() < 2:
            train_idx, test_idx = train_test_split(
                range(len(x)), test_size=args.test_size, random_state=args.seed, stratify=y
            )
    else:
        train_idx, test_idx = train_test_split(
            range(len(x)), test_size=args.test_size, random_state=args.seed, stratify=y
        )

    model = XGBClassifier(
        n_estimators=350,
        max_depth=5,
        learning_rate=0.05,
        subsample=0.85,
        colsample_bytree=0.85,
        eval_metric="logloss",
        random_state=args.seed,
        n_jobs=-1,
    )
    model.fit(x.iloc[list(train_idx)], y.iloc[list(train_idx)])
    prediction = model.predict(x.iloc[list(test_idx)])
    report = classification_report(y.iloc[list(test_idx)], prediction, digits=4, output_dict=True, zero_division=0)
    print(classification_report(y.iloc[list(test_idx)], prediction, digits=4, zero_division=0))

    metadata = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "training_rows": len(train_idx),
        "test_rows": len(test_idx),
        "positive_rows": int(y.sum()),
        "negative_rows": int((1 - y).sum()),
        "classification_report": report,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "feature_names": FEATURE_NAMES, "metadata": metadata}, output)

    metrics_output = Path(args.metrics_output) if args.metrics_output else output.with_suffix(".metrics.json")
    metrics_output.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved model: {output}")
    print(f"Saved metrics: {metrics_output}")


if __name__ == "__main__":
    main()
