from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Iterable


class UnionFind:
    def __init__(self):
        self.parent: dict[str, str] = {}
        self.members: dict[str, set[str]] = {}

    def find(self, value: str) -> str:
        self.parent.setdefault(value, value)
        self.members.setdefault(value, {value})
        if self.parent[value] != value:
            self.parent[value] = self.find(self.parent[value])
        return self.parent[value]

    def union(self, left: str, right: str) -> str:
        a, b = self.find(left), self.find(right)
        if a == b:
            return a
        if len(self.members[a]) < len(self.members[b]):
            a, b = b, a
        self.parent[b] = a
        self.members[a].update(self.members.pop(b))
        return a

    def cluster_members(self, value: str) -> set[str]:
        return self.members[self.find(value)]


@dataclass
class MatchEdge:
    left: str
    right: str
    probability: float
    must_not_link: bool = False
    evidence: dict[str, Any] | None = None


def build_clusters(
    record_ids: Iterable[str],
    edges: Iterable[MatchEdge],
    threshold: float = 0.85,
    record_sources: dict[str, str] | None = None,
) -> list[list[str]]:
    ids = list(record_ids)
    edges = list(edges)
    uf = UnionFind()
    for record_id in ids:
        uf.find(record_id)

    forbidden: set[frozenset[str]] = {
        frozenset((edge.left, edge.right)) for edge in edges if edge.must_not_link
    }
    positive_edges = sorted(
        (edge for edge in edges if not edge.must_not_link and edge.probability >= threshold),
        key=lambda edge: (-edge.probability, edge.left, edge.right),
    )

    def can_merge(left: str, right: str) -> bool:
        left_members = uf.cluster_members(left)
        right_members = uf.cluster_members(right)
        for a in left_members:
            for b in right_members:
                if frozenset((a, b)) in forbidden:
                    return False
        if record_sources:
            left_sources = {record_sources.get(value) for value in left_members}
            right_sources = {record_sources.get(value) for value in right_members}
            if (left_sources & right_sources) - {None}:
                return False
        return True

    for edge in positive_edges:
        if uf.find(edge.left) != uf.find(edge.right) and can_merge(edge.left, edge.right):
            uf.union(edge.left, edge.right)

    clusters: dict[str, list[str]] = defaultdict(list)
    for record_id in ids:
        clusters[uf.find(record_id)].append(record_id)
    return [sorted(cluster) for cluster in clusters.values()]


def select_value(records: list[dict], field: str, source_trust: dict[str, float] | None = None) -> tuple[Any, list[dict]]:
    source_trust = source_trust or {}
    candidates = []
    for record in records:
        value = record.get(field)
        if value in (None, "", [], {}):
            continue
        candidates.append(
            {
                "value": value,
                "source": record.get("source"),
                "source_product_id": record.get("source_product_id"),
                "url": record.get("url"),
                "crawl_time": record.get("crawl_time"),
                "trust": source_trust.get(record.get("source"), 1.0),
            }
        )
    if not candidates:
        return None, []
    counts = Counter(str(candidate["value"]) for candidate in candidates)
    for candidate in candidates:
        candidate["agreement"] = counts[str(candidate["value"])]
        candidate["score"] = candidate["trust"] + 0.25 * candidate["agreement"]
    selected = max(candidates, key=lambda candidate: (candidate["score"], candidate.get("crawl_time") or ""))
    return selected["value"], candidates


def merge_specifications(records: list[dict]) -> tuple[dict[str, Any], dict[str, Any]]:
    values: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        for key, value in (record.get("canonical_specifications") or {}).items():
            values[key].append(
                {
                    "value": value,
                    "source": record.get("source"),
                    "source_product_id": record.get("source_product_id"),
                }
            )
    selected: dict[str, Any] = {}
    provenance: dict[str, Any] = {}
    for key, candidates in values.items():
        counts = Counter(str(candidate["value"]) for candidate in candidates)
        winner = max(candidates, key=lambda candidate: counts[str(candidate["value"])])
        selected[key] = winner["value"]
        provenance[key] = {"selected": winner["value"], "evidence": candidates, "fusion_rule": "majority"}
    return selected, provenance


def build_canonical_record(
    records: list[dict],
    canonical_id: str,
    source_trust: dict[str, float] | None = None,
    match_evidence: list[dict[str, Any]] | None = None,
) -> dict:
    canonical: dict[str, Any] = {
        "_id": canonical_id,
        "canonical_product_id": canonical_id,
        "record_type": "canonical_product",
    }
    provenance: dict[str, Any] = {}
    for field in ("title", "brand", "category", "model", "description"):
        selected, evidence = select_value(records, field, source_trust)
        canonical[field] = selected
        provenance[field] = {
            "selected": selected,
            "evidence": evidence,
            "fusion_rule": "trust+agreement+recency",
        }

    canonical["ram_gb"], provenance["ram_gb"] = select_value(records, "ram_gb", source_trust)
    canonical["storage_gb"], provenance["storage_gb"] = select_value(records, "storage_gb", source_trust)
    canonical["specifications"], provenance["specifications"] = merge_specifications(records)

    canonical["images"] = list(dict.fromkeys(url for record in records for url in (record.get("images") or [])))
    canonical["colors"] = list(dict.fromkeys(color for record in records for color in (record.get("colors") or [])))
    canonical["offers"] = sorted(
        [
            {
                key: record.get(key)
                for key in (
                    "source",
                    "source_product_id",
                    "price",
                    "original_price",
                    "currency",
                    "availability",
                    "url",
                    "crawl_time",
                )
            }
            for record in records
        ],
        key=lambda offer: (offer.get("price") is None, offer.get("price") or 0),
    )
    canonical["source_records"] = [f"{record.get('source')}::{record.get('source_product_id')}" for record in records]
    canonical["provenance"] = provenance
    canonical["match_evidence"] = match_evidence or []
    canonical["integration_metadata"] = {
        "open_world": True,
        "fusion_strategy": "attribute-level truth discovery",
        "source_count": len({record.get("source") for record in records}),
        "record_count": len(records),
    }
    return canonical
