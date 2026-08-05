import json
from pathlib import Path

from integration.mapping import MappingRegistry, SourceToGlobalMapper

ROOT = Path(__file__).resolve().parents[1]


def records():
    path = ROOT / "sample_data/source_records/source_records.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_all_sources_map_to_global_schema():
    mapper = SourceToGlobalMapper(MappingRegistry(ROOT / "config/mappings"))
    output = [mapper.map_record(row) for row in records()]
    assert len(output) == 4
    assert all("iphone 13 128gb" in row["entities"]["Product"]["name"]["value"] for row in output)
    assert all(row["entities"]["Offer"]["price"]["value"] > 0 for row in output)
    assert all(row["lineage"] for row in output)


def test_provenance_keeps_source_field_and_raw_value():
    mapper = SourceToGlobalMapper(MappingRegistry(ROOT / "config/mappings"))
    output = mapper.map_record(records()[0])
    evidence = output["entities"]["Offer"]["price"]["evidence"][0]
    assert evidence["source_field"] == "local.sale_price"
    assert evidence["raw_value"] == "13.990.000₫"
    assert evidence["mapping_id"] == "vts-p5"
