from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from integration.mapping.models import Evidence, IntegratedValue
from integration.mapping.transforms import TRANSFORMS


class MappingError(ValueError):
    pass


def get_path(document: dict[str, Any], path: str, default: Any = None) -> Any:
    current: Any = document
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return default
    return current


def set_path(document: dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    current = document
    for part in parts[:-1]:
        current = current.setdefault(part, {})
    current[parts[-1]] = value


class MappingRegistry:
    def __init__(self, mapping_dir: str | Path):
        self.mapping_dir = Path(mapping_dir)
        self._mappings: dict[str, dict[str, Any]] = {}
        self.reload()

    def reload(self) -> None:
        self._mappings.clear()
        for path in sorted(self.mapping_dir.glob("*.yaml")):
            config = yaml.safe_load(path.read_text(encoding="utf-8"))
            source = config.get("source")
            if not source:
                raise MappingError(f"Mapping {path} does not define source")
            config["_path"] = str(path)
            self._mappings[source] = config

    def get(self, source: str) -> dict[str, Any]:
        try:
            return self._mappings[source]
        except KeyError as exc:
            raise MappingError(f"No mapping configured for source={source}") from exc

    @property
    def sources(self) -> list[str]:
        return sorted(self._mappings)


class SourceToGlobalMapper:
    """Execute source-to-global mappings and retain evidence for every target value.

    The YAML files declare both a LAV description and executable GAV/GLAV rules.
    LAV is metadata for source discovery/query reformulation; GAV/GLAV rules are
    materialized here to create integrated facts.
    """

    def __init__(self, registry: MappingRegistry):
        self.registry = registry

    def map_record(self, record: dict[str, Any]) -> dict[str, Any]:
        source = record.get("source")
        config = self.registry.get(source)
        source_id = str(record.get("source_product_id") or "")
        if not source_id:
            raise MappingError("source_product_id is required")

        result: dict[str, Any] = {
            "record_type": "integrated_fact",
            "global_schema": config.get("global_schema", "commerce_global_v1"),
            "mapping_version": config.get("version", "1"),
            "mapping_strategy": config.get("strategy", "GLAV"),
            "source": source,
            "source_product_id": source_id,
            "source_record_ref": f"{source}::{source_id}",
            "url": record.get("url"),
            "crawl_time": record.get("crawl_time"),
            "entities": {},
            "lineage": [],
        }

        context = {
            "category_map": config.get("category_map", {}),
        }
        for rule in config.get("rules", []):
            mapping_id = rule["id"]
            source_path = rule["source"]
            target_path = rule["target"]
            raw_value = get_path(record, source_path)
            if raw_value in (None, "", [], {}):
                for fallback in rule.get("fallback", []):
                    raw_value = get_path(record, fallback)
                    if raw_value not in (None, "", [], {}):
                        source_path = fallback
                        break
            transform_name = rule.get("transform", "identity")
            transform = TRANSFORMS.get(transform_name)
            if transform is None:
                raise MappingError(f"Unknown transform={transform_name} in {mapping_id}")
            kwargs = {**context, **rule.get("params", {})}
            value = transform(raw_value, **kwargs)
            if value in (None, "", [], {}):
                if rule.get("required"):
                    raise MappingError(f"Required mapping {mapping_id} produced empty value")
                continue
            evidence = Evidence(
                source=source,
                source_product_id=source_id,
                source_field=source_path,
                raw_value=raw_value,
                transform=transform_name,
                mapping_id=mapping_id,
                url=record.get("url"),
                crawl_time=record.get("crawl_time"),
                confidence=float(rule.get("confidence", 1.0)),
            )
            integrated = IntegratedValue(value=value, evidence=[evidence], confidence=evidence.confidence)
            set_path(result["entities"], target_path, integrated.asdict())
            result["lineage"].append(evidence.asdict())

        self._apply_tgds(result, config.get("tgds", []))
        return result

    @staticmethod
    def _apply_tgds(result: dict[str, Any], tgds: list[dict[str, Any]]) -> None:
        """Materialize simple GLAV/TGD consequences declared in mapping files."""
        for tgd in tgds:
            when = tgd.get("when")
            if when and get_path(result["entities"], when) in (None, "", [], {}):
                continue
            for assignment in tgd.get("then", []):
                target = assignment["target"]
                if "constant" in assignment:
                    value = assignment["constant"]
                else:
                    source = assignment.get("copy")
                    value = get_path(result["entities"], source) if source else None
                if value not in (None, "", [], {}):
                    set_path(result["entities"], target, value)
            result.setdefault("applied_tgds", []).append(tgd.get("id"))


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows
