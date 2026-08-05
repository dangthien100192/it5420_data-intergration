from product_crawler.elasticsearch_schema import build_search_document


def test_search_projection_excludes_polymorphic_lineage_raw_values():
    source = {
        "source": "viettelstore",
        "source_product_id": "339630",
        "title": "iPhone 16 Pro Max 256GB",
        "price": 36490000,
        "specifications": {"Bộ nhớ": "256 GB"},
        "local": {"sale_price": 36490000},
        "field_provenance": {"price": "jsonld"},
        "integrated_fact": {
            "global_schema": "commerce_global_v1",
            "mapping_strategy": "GLAV",
            "mapping_version": "2.0",
            "source_record_ref": "viettelstore::339630",
            "lineage": [
                {"raw_value": "Apple"},
                {"raw_value": 36490000},
                {"raw_value": {"Bộ nhớ": "256 GB"}},
            ],
        },
    }

    result = build_search_document(source)

    assert "integrated_fact" not in result
    assert "local" not in result
    assert "field_provenance" not in result
    assert result["integration"]["lineage_count"] == 3
    assert result["price"] == 36490000
