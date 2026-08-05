from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class Evidence:
    source: str
    source_product_id: str
    source_field: str
    raw_value: Any
    transform: str
    mapping_id: str
    url: str | None = None
    crawl_time: str | None = None
    confidence: float = 1.0

    def asdict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "source_product_id": self.source_product_id,
            "source_field": self.source_field,
            "raw_value": self.raw_value,
            "transform": self.transform,
            "mapping_id": self.mapping_id,
            "url": self.url,
            "crawl_time": self.crawl_time,
            "confidence": self.confidence,
        }


@dataclass(slots=True)
class IntegratedValue:
    value: Any
    evidence: list[Evidence] = field(default_factory=list)
    confidence: float = 1.0

    def asdict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "confidence": self.confidence,
            "evidence": [item.asdict() for item in self.evidence],
        }
