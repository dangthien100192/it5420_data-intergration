from integration.normalize import normalize_text


def test_normalize_units_and_noise():
    value = normalize_text("Apple iPhone 15 Pro Max - 256 GB Chính hãng VN/A, trả góp 0%")
    assert "256gb" in value
    assert "chính hãng" not in value
