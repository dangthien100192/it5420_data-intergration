from integration.candidate_generation import CandidatePair
from integration.features import ProductRecord, must_not_link, pair_features, rule_probability


def test_pro_max_vs_base_model_is_must_not_link_hard_negative():
    left = ProductRecord(
        title="iPhone 16 256GB",
        brand="APPLE",
        model="iphone 16",
        storage=256,
        category="PHONE",
    )
    right = ProductRecord(
        title="iPhone 16 Pro Max 256GB",
        brand="APPLE",
        model="iphone 16 pro max",
        storage=256,
        category="PHONE",
    )
    features = pair_features(left, right)
    blocked, reasons = must_not_link(left, right, features)
    assert blocked is True
    assert "model_variant_conflict" in reasons
    assert rule_probability(features) == 0.0


def test_same_model_different_storage_is_hard_negative_candidate():
    pair = CandidatePair(
        pair_id="pair-1",
        left_ref="a::1",
        right_ref="b::2",
        left={
            "source": "a",
            "source_product_id": "1",
            "title": "iPhone 16 128GB",
            "brand": "APPLE",
            "category": "PHONE",
            "model": "iphone 16",
            "storage_gb": 128,
        },
        right={
            "source": "b",
            "source_product_id": "2",
            "title": "Apple iPhone 16 256GB",
            "brand": "APPLE",
            "category": "PHONE",
            "model": "iphone 16",
            "storage_gb": 256,
        },
        blocking_reasons=["brand_model"],
        preliminary_score=0.9,
    )
    document = pair.as_document()
    assert document["must_not_link"] is True
    assert "storage_conflict" in document["contradiction_reasons"]
    assert document["hard_negative_candidate"] is True
