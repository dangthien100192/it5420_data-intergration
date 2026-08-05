import pytest
from itemadapter import ItemAdapter
from scrapy.exceptions import DropItem

from integration.records import normalize_product_document
from product_crawler.items import ProductItem
from product_crawler.pipelines import ValidateProductPipeline
from product_crawler.utils.product_page import non_product_reasons


@pytest.mark.parametrize(
    ("source_product_id", "title", "url"),
    [
        (
            "apple-iphone",
            "Điện thoại iPhone (Apple) chính hãng, giá rẻ, giảm đến 5tr",
            "https://fptshop.com.vn/dien-thoai/apple-iphone",
        ),
        (
            "apple-ipad",
            "iPad | Máy tính bảng Apple chính hãng, giá rẻ, giảm đến 5 triệu",
            "https://fptshop.com.vn/may-tinh-bang/apple-ipad",
        ),
        (
            "apple-macbook",
            "MacBook | Laptop Apple chính hãng, trợ giá cao, góp 0%",
            "https://fptshop.com.vn/may-tinh-xach-tay/apple-macbook",
        ),
    ],
)
def test_fpt_category_landing_is_rejected(source_product_id, title, url):
    record = {
        "source": "fptshop",
        "source_product_id": source_product_id,
        "title": title,
        "url": url,
        "price": None,
        "specifications": {},
    }
    assert "fptshop_category_landing" in non_product_reasons(record)
    with pytest.raises(ValueError, match="Non-product/category record"):
        normalize_product_document(record)


def test_real_fpt_product_without_category_marketing_is_kept():
    record = {
        "source": "fptshop",
        "source_product_id": "00929534",
        "title": "OPPO Reno16 F 5G 8GB",
        "url": "https://fptshop.com.vn/dien-thoai/oppo-reno16-f",
        "price": 15990000,
        "specifications": {"RAM": "8 GB"},
    }
    assert non_product_reasons(record) == []
    assert normalize_product_document(record)["record_ref"] == "fptshop::00929534"


def test_validate_pipeline_drops_category_record_before_storage():
    item = ProductItem(
        source="fptshop",
        source_product_id="apple-iphone",
        title="Điện thoại iPhone (Apple) chính hãng, giá rẻ, giảm đến 5tr",
        url="https://fptshop.com.vn/dien-thoai/apple-iphone",
        price=None,
        specifications={},
    )
    with pytest.raises(DropItem, match="Non-product/category page"):
        ValidateProductPipeline().process_item(item)
