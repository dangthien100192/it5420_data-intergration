from datetime import datetime, timedelta

from scrapy.http import HtmlResponse, Request

from product_crawler.spiders.base_product import BaseProductSpider


def make_response(html: str) -> HtmlResponse:
    request = Request("https://example.com/product")
    return HtmlResponse(
        url=request.url,
        request=request,
        body=html.encode("utf-8"),
        encoding="utf-8",
    )


def test_vietnam_timezone_has_utc_plus_7():
    tz = BaseProductSpider.vietnam_timezone()
    assert datetime(2026, 1, 1, tzinfo=tz).utcoffset() == timedelta(hours=7)


def test_breadcrumb_case_insensitive_aria_label_without_css4_flag():
    response = make_response(
        '<html><body><nav aria-label="BreadCrumb">'
        '<a>Trang chủ</a><a>Điện thoại</a><a>Sản phẩm</a>'
        '</nav></body></html>'
    )
    spider = BaseProductSpider()
    assert spider.extract_breadcrumbs(response) == [
        "Trang chủ",
        "Điện thoại",
        "Sản phẩm",
    ]
