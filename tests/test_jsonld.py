from pathlib import Path

from scrapy.http import HtmlResponse

from product_crawler.utils.jsonld import additional_properties, find_product_schema, offer_values

ROOT = Path(__file__).resolve().parents[1]


def test_product_jsonld():
    body = (ROOT / "tests/fixtures/product_jsonld.html").read_bytes()
    response = HtmlResponse(url="https://example.vn/test", body=body, encoding="utf-8")
    product = find_product_schema(response)
    assert product["sku"] == "IP15PM256"
    assert offer_values(product)["price"] == 24990000
    assert additional_properties(product)["Bộ nhớ trong"] == "256 GB"
