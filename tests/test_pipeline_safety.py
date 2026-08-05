from product_crawler.pipelines import sanitize_bson_value


def test_bson_sanitizer_removes_out_of_range_price():
    document = {
        "price": 21_990_000,
        "original_price": 10**70,
        "lineage": [{"raw_value": 10**70}],
    }
    safe = sanitize_bson_value(document)
    assert safe["price"] == 21_990_000
    assert safe["original_price"] is None
    assert isinstance(safe["lineage"][0]["raw_value"], str)
