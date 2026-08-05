import pytest

from product_crawler.utils.product_page import (
    is_fptshop_listing_url,
    is_fptshop_product_candidate_url,
)


@pytest.mark.parametrize(
    "url",
    [
        "https://fptshop.com.vn/may-tinh-bang/oppo",
        "https://fptshop.com.vn/may-tinh-bang/kem-ban-phim",
        "https://fptshop.com.vn/may-tinh-bang/apple-ipad",
        "https://fptshop.com.vn/may-tinh-bang/honor",
        "https://fptshop.com.vn/dien-thoai/dien-thoai-5g",
        "https://fptshop.com.vn/may-tinh-xach-tay/gigabyte",
        "https://fptshop.com.vn/dien-thoai/samsung",
        "https://fptshop.com.vn/may-tinh-xach-tay/apple-macbook",
        "https://fptshop.com.vn/dien-thoai/honor",
        "https://fptshop.com.vn/may-tinh-xach-tay/masstel",
        "https://fptshop.com.vn/dien-thoai/vivo",
        "https://fptshop.com.vn/may-tinh-bang/samsung",
        "https://fptshop.com.vn/may-tinh-bang/masstel",
        "https://fptshop.com.vn/dien-thoai/tecno",
        "https://fptshop.com.vn/may-tinh-bang/redmagic",
        "https://fptshop.com.vn/dien-thoai/apple-iphone",
        "https://fptshop.com.vn/dien-thoai/dien-thoai-gap",
        "https://fptshop.com.vn/may-tinh-bang/huawei",
        "https://fptshop.com.vn/may-tinh-xach-tay",
        "https://fptshop.com.vn/dien-thoai/zte",
        "https://fptshop.com.vn/may-tinh-bang/lenovo",
        "https://fptshop.com.vn/may-tinh-bang/xiaomi",
        "https://fptshop.com.vn/may-tinh-bang/joystar",
        "https://fptshop.com.vn/may-tinh-bang/tcl",
        "https://fptshop.com.vn/dien-thoai/nokia",
        "https://fptshop.com.vn/may-tinh-xach-tay/asus",
        "https://fptshop.com.vn/dien-thoai/realme",
        "https://fptshop.com.vn/dien-thoai/masstel",
        "https://fptshop.com.vn/may-tinh-bang",
        "https://fptshop.com.vn/dien-thoai/xiaomi-poco-series",
    ],
)
def test_observed_fpt_listing_urls_are_not_product_candidates(url):
    assert is_fptshop_listing_url(url)
    assert not is_fptshop_product_candidate_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://fptshop.com.vn/dien-thoai/oppo-reno16-f",
        "https://fptshop.com.vn/dien-thoai/xiaomi-17t",
        "https://fptshop.com.vn/dien-thoai/iphone-17-pro-max",
        "https://fptshop.com.vn/may-tinh-xach-tay/macbook-air-m4",
        "https://fptshop.com.vn/may-tinh-bang/ipad-air-11-m2-2024",
        "https://fptshop.com.vn/dien-thoai/oppo-find-n",
    ],
)
def test_fpt_product_detail_urls_are_candidates(url):
    assert not is_fptshop_listing_url(url)
    assert is_fptshop_product_candidate_url(url)
