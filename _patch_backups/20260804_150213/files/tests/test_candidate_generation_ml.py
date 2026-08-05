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
