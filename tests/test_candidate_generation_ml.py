from integration.candidate_generation import generate_candidate_pairs


def test_candidate_generation_only_cross_source_and_deterministic():
    records = [
        {"record_ref": "a::1", "source": "a", "source_product_id": "1", "title": "iPhone 16 128GB", "brand": "Apple", "category": "PHONE", "model": "iphone 16", "storage_gb": 128},
        {"record_ref": "b::2", "source": "b", "source_product_id": "2", "title": "Apple iPhone 16 128 GB", "brand": "Apple", "category": "PHONE", "model": "iphone 16", "storage_gb": 128},
        {"record_ref": "a::3", "source": "a", "source_product_id": "3", "title": "iPhone 16 256GB", "brand": "Apple", "category": "PHONE", "model": "iphone 16", "storage_gb": 256},
    ]
    pairs = generate_candidate_pairs(records)
    refs = {(pair.left_ref, pair.right_ref) for pair in pairs}
    assert ("a::1", "b::2") in refs
    assert all(left.split("::")[0] != right.split("::")[0] for left, right in refs)
    assert len({pair.pair_id for pair in pairs}) == len(pairs)


def test_exact_sku_with_missing_ram_clears_default_threshold():
    records = [
        {
            "record_ref": "fptshop::00921799",
            "source": "fptshop",
            "source_product_id": "00921799",
            "title": "iPhone 17 Pro Max",
            "brand": "Apple",
            "category": "PHONE",
            "model": "iphone 17 pro max",
            "ram_gb": 12,
            "storage_gb": 256,
            "price": 34990000,
        },
        {
            "record_ref": "viettelstore::355086",
            "source": "viettelstore",
            "source_product_id": "355086",
            "title": "iPhone 17 Pro Max 256GB",
            "brand": "Apple",
            "category": "PHONE",
            "model": "iphone 17 pro max",
            "ram_gb": None,
            "storage_gb": 256,
            "price": 34990000,
        },
    ]

    pairs = generate_candidate_pairs(records)
    assert len(pairs) == 1
    document = pairs[0].as_document()
    assert document["must_not_link"] is False
    assert document["contradiction_reasons"] == []
    assert document["rule_probability"] >= 0.95


def test_exact_model_different_storage_remains_hard_negative():
    records = [
        {
            "record_ref": "fptshop::00921799",
            "source": "fptshop",
            "source_product_id": "00921799",
            "title": "iPhone 17 Pro Max",
            "brand": "Apple",
            "category": "PHONE",
            "model": "iphone 17 pro max",
            "storage_gb": 256,
        },
        {
            "record_ref": "viettelstore::355088",
            "source": "viettelstore",
            "source_product_id": "355088",
            "title": "iPhone 17 Pro Max 512GB",
            "brand": "Apple",
            "category": "PHONE",
            "model": "iphone 17 pro max",
            "storage_gb": 512,
        },
    ]

    pairs = generate_candidate_pairs(records)
    assert len(pairs) == 1
    document = pairs[0].as_document()
    assert document["must_not_link"] is True
    assert "storage_conflict" in document["contradiction_reasons"]
    assert document["rule_probability"] == 0.0


def test_exact_sku_allows_omitted_connectivity_suffix():
    records = [
        {
            "record_ref": "fptshop::00928166",
            "source": "fptshop",
            "source_product_id": "00928166",
            "title": "Oppo Find X9 Ultra 5G 12GB",
            "brand": "OPPO",
            "category": "PHONE",
            "model": "find x9 ultra 5g",
            "ram_gb": 12,
            "storage_gb": 512,
            "price": 49990000,
        },
        {
            "record_ref": "viettelstore::365754",
            "source": "viettelstore",
            "source_product_id": "365754",
            "title": "OPPO Find X9 Ultra 12GB 512GB",
            "brand": "OPPO",
            "category": "PHONE",
            "model": "find x9 ultra",
            "ram_gb": 12,
            "storage_gb": 512,
            "price": 49990000,
        },
    ]

    pairs = generate_candidate_pairs(records)
    assert len(pairs) == 1
    document = pairs[0].as_document()
    assert document["must_not_link"] is False
    assert document["rule_probability"] >= 0.95
