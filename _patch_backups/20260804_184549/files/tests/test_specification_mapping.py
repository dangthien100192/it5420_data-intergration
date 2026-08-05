from integration.specification_mapping import map_specifications


def test_spec_aliases_and_units():
    facts = map_specifications("x", "1", {"Dung lượng": "1 TB", "Pin": "5000 mAh"})
    by_key = {row["canonical_key"]: row for row in facts}
    assert by_key["storage_gb"]["normalized_value"] == {"value": 1024, "unit": "GB"}
    assert by_key["battery_mah"]["normalized_value"] == {"value": 5000, "unit": "MAH"}


def test_textual_cpu_is_preserved_and_battery_duration_is_not_capacity():
    facts = map_specifications(
        "fptshop",
        "1",
        {
            "Chip xử lý (CPU)": "Apple A19 Pro",
            "Thời lượng pin": "37 Giờ",
        },
    )
    by_key = {row["canonical_key"]: row for row in facts}
    assert by_key["cpu"]["normalized_value"] == {"value": "Apple A19 Pro", "unit": None}
    assert "battery_mah" not in by_key
    assert any(key.startswith("other::") for key in by_key)
