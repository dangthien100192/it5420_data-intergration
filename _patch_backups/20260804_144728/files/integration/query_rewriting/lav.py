from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from integration.mapping.engine import MappingRegistry


@dataclass(slots=True)
class GlobalQuery:
    entity: str
    attributes: list[str]
    filters: dict[str, Any]


class LAVQueryRewriter:
    """Educational but executable source-selection/reformulation layer.

    It uses each source's LAV declaration to select sources capable of answering
    a global query, then rewrites global filters to local source paths.
    """

    def __init__(self, registry: MappingRegistry):
        self.registry = registry

    def rewrite(self, query: GlobalQuery) -> list[dict[str, Any]]:
        plans: list[dict[str, Any]] = []
        for source in self.registry.sources:
            mapping = self.registry.get(source)
            lav = mapping.get("lav", {})
            if query.entity not in lav.get("covers", []):
                continue
            target_to_source = {
                rule["target"]: rule["source"]
                for rule in mapping.get("rules", [])
            }
            if any(attr not in target_to_source for attr in query.attributes):
                continue
            local_filters = {}
            unsupported = []
            for global_attr, value in query.filters.items():
                local_attr = target_to_source.get(global_attr)
                if local_attr:
                    local_filters[local_attr] = value
                else:
                    unsupported.append(global_attr)
            plans.append({
                "source": source,
                "source_view": lav.get("view_name"),
                "project": {attr: target_to_source[attr] for attr in query.attributes},
                "filters": local_filters,
                "post_filters": unsupported,
                "access_pattern": lav.get("access_pattern", "crawl"),
                "completeness": lav.get("completeness", "open_world"),
            })
        return plans
