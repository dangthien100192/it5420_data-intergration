from integration.specification_mapping import map_specifications


def test_spec_aliases_and_units():
    facts = map_specifications("x", "1", {"Dung lượng": "1 TB", "Pin": "5000 mAh"})
    by_key = {row["canonical_key"]: row for row in facts}
    assert by_key["storage_gb"]["normalized_value"] == {"value": 1024, "unit": "GB"}
    assert by_key["battery_mah"]["normalized_value"] == {"value": 5000, "unit": "MAH"}
