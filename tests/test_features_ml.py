from integration.features import ProductRecord, must_not_link, pair_features, rule_probability


def test_storage_conflict_is_must_not_link():
    left = ProductRecord(title="iPhone 16 128GB", brand="Apple", model="iPhone 16", storage=128, category="PHONE")
    right = ProductRecord(title="iPhone 16 256GB", brand="Apple", model="iPhone 16", storage=256, category="PHONE")
    features = pair_features(left, right)
    blocked, reasons = must_not_link(left, right, features)
    assert blocked is True
    assert "storage_conflict" in reasons
    assert rule_probability(features) == 0.0


def test_same_variant_has_high_rule_score():
    left = ProductRecord(title="Apple iPhone 16 128GB", brand="Apple", model="iPhone 16", storage=128, category="PHONE", price=19990000)
    right = ProductRecord(title="Điện thoại iPhone 16 128 GB", brand="Apple", model="iPhone 16", storage=128, category="PHONE", price=20490000)
    features = pair_features(left, right)
    assert rule_probability(features) > 0.7
