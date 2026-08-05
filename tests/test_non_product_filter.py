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


@pytest.mark.parametrize(
    "record",
    [
        {
            "source": "fptshop",
            "source_product_id": "kem-ban-phim",
            "title": "Máy tính bảng kèm bàn phím - FPTShop.com.vn",
            "url": "https://fptshop.com.vn/may-tinh-bang/kem-ban-phim",
            "price": None,
            "brand": None,
            "availability": None,
            "description": (
                "Mua Máy tính bảng kèm bàn phím hàng 100% chính hãng, "
                "nhiều khuyến mãi hấp dẫn. Mua trực tuyến giá rẻ hơn."
            ),
            "specifications": {},
            "images": ["https://cdn2.fptshop.com.vn/estore-v2/img/thumb.webp"],
            "extraction_method": "fallback_selectors",
        },
        {
            "source": "fptshop",
            "source_product_id": "gigabyte",
            "title": "Laptop Gigabyte Gaming | Cấu hình mạnh, giá tốt, có trả góp",
            "url": "https://fptshop.com.vn/may-tinh-xach-tay/gigabyte",
            "price": None,
            "brand": None,
            "availability": None,
            "description": "Mua laptop gaming Gigabyte, trả góp 0%, bảo hành chính hãng.",
            "specifications": {},
            "images": ["https://cdn2.fptshop.com.vn/estore-v2/img/thumb.webp"],
            "extraction_method": "fallback_selectors",
        },
        {
            "source": "fptshop",
            "source_product_id": "masstel",
            "title": "Laptop Masstel | Máy tính học online giá siêu rẻ",
            "url": "https://fptshop.com.vn/may-tinh-xach-tay/masstel",
            "price": None,
            "brand": None,
            "availability": None,
            "description": "Cam kết chính hãng, trả góp 0%.",
            "specifications": {},
            "images": ["https://cdn2.fptshop.com.vn/estore-v2/img/thumb.webp"],
            "extraction_method": "fallback_selectors",
        },
        {
            "source": "fptshop",
            "source_product_id": "redmagic",
            "title": "REDMAGIC - FPTShop.com.vn",
            "url": "https://fptshop.com.vn/may-tinh-bang/redmagic",
            "price": None,
            "brand": None,
            "availability": None,
            "description": "Mua REDMAGIC hàng 100% chính hãng, khuyến mãi hấp dẫn.",
            "specifications": {},
            "images": ["https://cdn2.fptshop.com.vn/estore-v2/img/thumb.webp"],
            "extraction_method": "fallback_selectors",
        },
    ],
)
def test_new_fpt_fallback_landing_examples_are_rejected(record):
    assert "fptshop_category_landing" in non_product_reasons(record)
    with pytest.raises(ValueError, match="Non-product/category record"):
        normalize_product_document(record)


def test_fpt_catalog_price_table_is_not_product_specs():
    record = {
        "source": "fptshop",
        "source_product_id": "apple-ipad",
        "title": "iPad | Máy tính bảng Apple chính hãng, giá rẻ, giảm đến 5 triệu",
        "url": "https://fptshop.com.vn/may-tinh-bang/apple-ipad",
        "price": None,
        "brand": None,
        "availability": None,
        "description": "Mua iPad Pro, iPad Air chính hãng Apple, trả góp 0%.",
        "specifications": {
            "Dòng iPad": "Giá tham khảo từ",
            "iPad Air 11 M2 2024": "17.990.000",
            "iPad Air 13 M2 2024": "22.490.000",
            "iPad Gen 10 2022": "12.990.000",
        },
        "images": ["https://cdn2.fptshop.com.vn/estore-v2/img/thumb.webp"],
        "extraction_method": "fallback_selectors",
    }
    reasons = non_product_reasons(record)
    assert "catalog_price_table_as_specs" in reasons
    assert "fptshop_catalog_listing" in reasons


def test_out_of_stock_real_product_with_real_detail_evidence_is_kept():
    record = {
        "source": "fptshop",
        "source_product_id": "oppo-reno16-f",
        "title": "OPPO Reno16 F 5G 8GB",
        "url": "https://fptshop.com.vn/dien-thoai/oppo-reno16-f",
        "price": None,
        "brand": "OPPO",
        "availability": "https://schema.org/OutOfStock",
        "description": "OPPO Reno16 F 5G 8GB",
        "specifications": {"RAM": "8 GB", "Camera": "50 MP"},
        "images": ["https://cdn2.fptshop.com.vn/unsafe/oppo-reno16-f.png"],
        "extraction_method": "fallback_selectors",
    }
    assert non_product_reasons(record) == []
