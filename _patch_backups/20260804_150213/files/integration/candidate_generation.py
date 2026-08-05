from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Iterable

if TYPE_CHECKING:
    from elasticsearch import Elasticsearch
from rapidfuzz.fuzz import token_set_ratio

from integration.features import (
    ProductRecord,
    embedding_cosine,
    must_not_link,
    pair_features,
    rule_probability,
)
from integration.normalize import normalize_attribute, normalize_text


@dataclass
class Candidate:
    source: str
    source_product_id: str
    title: str
    score: float
    document: dict[str, Any]


@dataclass
class CandidatePair:
    pair_id: str
    left_ref: str
    right_ref: str
    left: dict[str, Any]
    right: dict[str, Any]
    blocking_reasons: list[str]
    preliminary_score: float

    def as_document(self) -> dict[str, Any]:
        left_record = ProductRecord.from_mapping(self.left)
        right_record = ProductRecord.from_mapping(self.right)
        features = pair_features(left_record, right_record)
        blocked, contradiction_reasons = must_not_link(left_record, right_record, features)
        hard_negative_candidate = bool(
            blocked
            and features.get("title_token_set", 0.0) >= 0.65
            and any(
                reason in contradiction_reasons
                for reason in (
                    "model_variant_conflict",
                    "model_number_conflict",
                    "storage_conflict",
                    "ram_conflict",
                )
            )
        )
        return {
            "_id": self.pair_id,
            "pair_id": self.pair_id,
            "left_ref": self.left_ref,
            "right_ref": self.right_ref,
            "left": self.left,
            "right": self.right,
            "blocking_reasons": self.blocking_reasons,
            "preliminary_score": self.preliminary_score,
            "features": features,
            "rule_probability": rule_probability(features),
            "must_not_link": blocked,
            "contradiction_reasons": contradiction_reasons,
            "hard_negative_candidate": hard_negative_candidate,
            "label": None,
            "label_status": "UNLABELED",
        }


def make_pair_id(left_ref: str, right_ref: str) -> str:
    ordered = sorted((left_ref, right_ref))
    return hashlib.sha256("||".join(ordered).encode("utf-8")).hexdigest()[:24]


def model_prefix(record: dict[str, Any]) -> str:
    tokens = normalize_text(record.get("model") or record.get("title")).split()
    informative = [token for token in tokens if len(token) >= 2][:3]
    return " ".join(informative)


def blocking_keys(record: dict[str, Any]) -> set[tuple[str, str]]:
    brand = normalize_attribute(record.get("brand"))
    category = normalize_attribute(record.get("category"))
    model = model_prefix(record)
    keys: set[tuple[str, str]] = set()
    if brand and category:
        keys.add(("brand_category", f"{brand}|{category}"))
    if brand and model:
        keys.add(("brand_model", f"{brand}|{model}"))
    if category and model:
        keys.add(("category_model", f"{category}|{model}"))
    if brand:
        keys.add(("brand", brand))
    return keys


def _ref(record: dict[str, Any]) -> str:
    return str(record.get("record_ref") or f"{record.get('source')}::{record.get('source_product_id')}")


def _preliminary_score(left: dict[str, Any], right: dict[str, Any]) -> float:
    title_score = token_set_ratio(normalize_text(left.get("title")), normalize_text(right.get("title"))) / 100.0
    model_score = token_set_ratio(normalize_text(left.get("model")), normalize_text(right.get("model"))) / 100.0
    brand_bonus = float(normalize_attribute(left.get("brand")) == normalize_attribute(right.get("brand")) and bool(left.get("brand")))
    category_bonus = float(normalize_attribute(left.get("category")) == normalize_attribute(right.get("category")) and bool(left.get("category")))
    vector_score = max(0.0, embedding_cosine(left.get("embedding"), right.get("embedding")))
    if vector_score:
        return min(1.0, 0.45 * title_score + 0.20 * model_score + 0.10 * brand_bonus + 0.05 * category_bonus + 0.20 * vector_score)
    return min(1.0, 0.55 * title_score + 0.25 * model_score + 0.12 * brand_bonus + 0.08 * category_bonus)


def generate_candidate_pairs(
    records: Iterable[dict[str, Any]],
    *,
    exclude_same_source: bool = True,
    min_preliminary_score: float = 0.18,
    max_pairs_per_record: int = 50,
    include_embedding_neighbors: bool = False,
    embedding_top_k: int = 10,
    embedding_min_cosine: float = 0.72,
    embedding_max_records: int = 5000,
) -> list[CandidatePair]:
    rows = list(records)
    by_ref = {_ref(row): row for row in rows}
    buckets: dict[tuple[str, str], list[str]] = defaultdict(list)
    for row in rows:
        ref = _ref(row)
        for key in blocking_keys(row):
            buckets[key].append(ref)

    reasons_by_pair: dict[tuple[str, str], set[str]] = defaultdict(set)
    for (reason, _), refs in buckets.items():
        unique_refs = sorted(set(refs))
        for index, left_ref in enumerate(unique_refs):
            for right_ref in unique_refs[index + 1 :]:
                left, right = by_ref[left_ref], by_ref[right_ref]
                if exclude_same_source and left.get("source") == right.get("source"):
                    continue
                reasons_by_pair[(left_ref, right_ref)].add(reason)

    if include_embedding_neighbors:
        embedded = [row for row in rows if row.get("embedding")]
        if len(embedded) > embedding_max_records:
            raise ValueError(
                f"Embedding neighbor generation is O(n^2) and is limited to {embedding_max_records} records; "
                "use Elasticsearch kNN for a larger dataset."
            )
        for left in embedded:
            left_ref = _ref(left)
            similarities = []
            for right in embedded:
                right_ref = _ref(right)
                if left_ref >= right_ref:
                    continue
                if exclude_same_source and left.get("source") == right.get("source"):
                    continue
                similarity = embedding_cosine(left.get("embedding"), right.get("embedding"))
                if similarity >= embedding_min_cosine:
                    similarities.append((similarity, right_ref))
            for _, right_ref in sorted(similarities, reverse=True)[:embedding_top_k]:
                reasons_by_pair[(left_ref, right_ref)].add("embedding_neighbor")

    candidates_by_ref: dict[str, list[CandidatePair]] = defaultdict(list)
    for (left_ref, right_ref), reasons in reasons_by_pair.items():
        left, right = by_ref[left_ref], by_ref[right_ref]
        score = _preliminary_score(left, right)
        if score < min_preliminary_score and "brand_model" not in reasons:
            continue
        pair = CandidatePair(
            pair_id=make_pair_id(left_ref, right_ref),
            left_ref=left_ref,
            right_ref=right_ref,
            left=left,
            right=right,
            blocking_reasons=sorted(reasons),
            preliminary_score=score,
        )
        candidates_by_ref[left_ref].append(pair)
        candidates_by_ref[right_ref].append(pair)

    selected_ids: set[str] = set()
    selected: list[CandidatePair] = []
    for ref, pairs in candidates_by_ref.items():
        del ref
        for pair in sorted(pairs, key=lambda item: (-item.preliminary_score, item.pair_id))[:max_pairs_per_record]:
            if pair.pair_id in selected_ids:
                continue
            selected_ids.add(pair.pair_id)
            selected.append(pair)
    return sorted(selected, key=lambda item: item.pair_id)


class ElasticsearchCandidateGenerator:
    """Elasticsearch blocking/candidate generation before the expensive pair classifier."""

    def __init__(self, client: "Elasticsearch", index: str = "raw-products-v2"):
        self.client = client
        self.index = index

    def search(
        self,
        product: dict,
        top_k: int = 20,
        exclude_same_source: bool = True,
    ) -> list[Candidate]:
        filters = []
        must_not = []
        if product.get("brand"):
            filters.append({"term": {"brand": product["brand"]}})
        if product.get("category"):
            filters.append({"term": {"category": product["category"]}})
        if exclude_same_source and product.get("source"):
            must_not.append({"term": {"source": product["source"]}})

        response = self.client.search(
            index=self.index,
            size=top_k,
            query={
                "bool": {
                    "must": [
                        {
                            "multi_match": {
                                "query": product.get("title", ""),
                                "fields": ["title^5", "brand^2", "description", "specifications.*"],
                                "type": "best_fields",
                                "fuzziness": "AUTO",
                            }
                        }
                    ],
                    "filter": filters,
                    "must_not": must_not,
                }
            },
        )
        return [
            Candidate(
                source=hit["_source"]["source"],
                source_product_id=hit["_source"]["source_product_id"],
                title=hit["_source"].get("title", ""),
                score=float(hit.get("_score") or 0.0),
                document=hit["_source"],
            )
            for hit in response["hits"]["hits"]
        ]
