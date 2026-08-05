from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from integration.features import FEATURE_NAMES, ProductRecord, must_not_link, pair_features, rule_probability
from integration.records import format_product_text


@dataclass
class ScoreResult:
    probability: float
    predicted_label: int
    threshold: float
    must_not_link: bool
    contradiction_reasons: list[str]
    components: dict[str, float]
    model_versions: dict[str, str]

    def as_document(self) -> dict[str, Any]:
        return {
            "probability": self.probability,
            "predicted_label": self.predicted_label,
            "threshold": self.threshold,
            "must_not_link": self.must_not_link,
            "contradiction_reasons": self.contradiction_reasons,
            "score_components": self.components,
            "model_versions": self.model_versions,
        }


class BaselineModel:
    def __init__(self, path: str | Path):
        import joblib

        self.path = str(path)
        artifact = joblib.load(path)
        if isinstance(artifact, dict) and "model" in artifact:
            self.model = artifact["model"]
            self.feature_names = artifact.get("feature_names") or FEATURE_NAMES
            self.metadata = artifact.get("metadata") or {}
        else:
            self.model = artifact
            self.feature_names = FEATURE_NAMES
            self.metadata = {}

    def predict_probability(self, features: dict[str, float]) -> float:
        import pandas as pd

        row = pd.DataFrame([[features.get(name, 0.0) for name in self.feature_names]], columns=self.feature_names)
        if hasattr(self.model, "predict_proba"):
            return float(self.model.predict_proba(row)[0][1])
        prediction = self.model.predict(row)[0]
        return float(prediction)


class PhoBERTCrossEncoder:
    def __init__(self, model_path: str | Path, max_length: int = 256):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.torch = torch
        self.path = str(model_path)
        self.max_length = max_length
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_path).to(self.device).eval()

    def predict_probability(self, left: dict[str, Any], right: dict[str, Any]) -> float:
        batch = self.tokenizer(
            format_product_text(left),
            format_product_text(right),
            truncation=True,
            max_length=self.max_length,
            return_tensors="pt",
        ).to(self.device)
        with self.torch.inference_mode():
            logits = self.model(**batch).logits
            probability = self.torch.softmax(logits, dim=-1)[0, 1]
        return float(probability.cpu())


def score_pair(
    pair: dict[str, Any],
    *,
    baseline: BaselineModel | None = None,
    cross_encoder: PhoBERTCrossEncoder | None = None,
    threshold: float = 0.85,
    rule_weight: float = 0.25,
    baseline_weight: float = 0.35,
    phobert_weight: float = 0.40,
) -> ScoreResult:
    left, right = pair["left"], pair["right"]
    features = pair.get("features") or pair_features(ProductRecord.from_mapping(left), ProductRecord.from_mapping(right))
    blocked, reasons = must_not_link(ProductRecord.from_mapping(left), ProductRecord.from_mapping(right), features)
    rule = rule_probability(features)
    components = {"rule": rule}
    versions = {"rule": "rule-v4-normalized-sku-floor"}

    if blocked:
        return ScoreResult(0.0, 0, threshold, True, reasons, components, versions)

    weighted_sum = rule * rule_weight
    total_weight = rule_weight

    if baseline is not None:
        probability = baseline.predict_probability(features)
        components["baseline"] = probability
        versions["baseline"] = baseline.path
        weighted_sum += probability * baseline_weight
        total_weight += baseline_weight

    if cross_encoder is not None:
        probability = cross_encoder.predict_probability(left, right)
        components["phobert_cross_encoder"] = probability
        versions["phobert_cross_encoder"] = cross_encoder.path
        weighted_sum += probability * phobert_weight
        total_weight += phobert_weight

    final = weighted_sum / max(total_weight, 1e-9)
    return ScoreResult(
        probability=round(float(final), 8),
        predicted_label=int(final >= threshold),
        threshold=threshold,
        must_not_link=False,
        contradiction_reasons=[],
        components=components,
        model_versions=versions,
    )
