from integration.records import normalize_product_document


def test_normalize_product_extracts_variant_attributes():
    product = normalize_product_document(
        {
            "source": "a",
            "source_product_id": "1",
            "title": "OPPO Reno16 F 5G 8GB 256GB",
            "brand": "Oppo",
            "category": "Điện thoại OPPO",
            "price": 15990000,
            "specifications": {"RAM": "8 GB", "Dung lượng": "256 GB"},
        }
    )
    assert product["brand"] == "OPPO"
    assert product["category"] == "PHONE"
    assert product["ram_gb"] == 8
    assert product["storage_gb"] == 256
    assert "reno16" in product["normalized_model"]
