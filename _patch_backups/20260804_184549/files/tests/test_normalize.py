from integration.normalize import normalize_text


def test_normalize_units_and_noise():
    value = normalize_text("Apple iPhone 15 Pro Max - 256 GB Chính hãng VN/A, trả góp 0%")
    assert "256gb" in value
    assert "chính hãng" not in value

from integration.normalize import extract_ram_storage
from integration.records import normalize_product_document


def test_lone_ram_capacity_is_not_promoted_to_storage():
    ram, storage = extract_ram_storage(
        "Oppo Find X9 Ultra 5G 12GB",
        {"RAM": "12 GB"},
        {"ram_gb": {"value": 12, "unit": "GB"}},
    )
    assert ram == 12
    assert storage is None


def test_storage_can_be_recovered_from_single_description_variant():
    ram, storage = extract_ram_storage(
        "Oppo Find X9 Ultra 5G 12GB",
        {"RAM": "12 GB"},
        {"ram_gb": {"value": 12, "unit": "GB"}},
        "OPPO Find X9 Ultra 5G (12GB/512GB) chính hãng",
    )
    assert ram == 12
    assert storage == 512


def test_normalize_product_document_fpt_find_x9_ultra():
    row = normalize_product_document({
        "source": "fptshop",
        "source_product_id": "00928166",
        "url": "https://example.test/oppo-find-x9-ultra",
        "title": "Oppo Find X9 Ultra 5G 12GB",
        "brand": "Oppo",
        "category": "Điện thoại OPPO",
        "description": "OPPO Find X9 Ultra 5G (12GB/512GB) chính hãng",
        "specifications": {"RAM": "12 GB"},
        "price": 49990000,
    })
    assert row["ram_gb"] == 12
    assert row["storage_gb"] == 512
