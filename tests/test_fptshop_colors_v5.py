from scrapy.http import HtmlResponse, Request

from product_crawler.spiders.fptshop import (
    FptShopSpider,
    clean_fpt_color_values,
)


def make_response(html: str) -> HtmlResponse:
    request = Request("https://fptshop.com.vn/dien-thoai/example")
    return HtmlResponse(
        url=request.url,
        request=request,
        body=html.encode("utf-8"),
        encoding="utf-8",
    )


def test_review_tab_values_are_not_colors():
    assert clean_fpt_color_values(
        ["Tất cả", "20", "Đánh giá", "18", "Bình luận", "232"]
    ) == []


def test_promotion_values_are_not_colors():
    assert clean_fpt_color_values(
        [
            "Xem thêm",
            "ưu đãi",
            "Khuyến mãi 1",
            "24.990.000đ",
            "22.490.000đ",
            "Giảm ngay 2,500,000đ áp dụng đến 07/08",
            "Tặng bảo hiểm 6 tháng rơi vỡ màn hình",
        ]
    ) == []


def test_valid_fpt_colors_are_preserved_and_deduplicated():
    assert clean_fpt_color_values(
        [" Xám Bạc ", "Đen Tuyền", "Xanh Navy", "xám bạc", "Cam Vũ Trụ"]
    ) == ["Xám Bạc", "Đen Tuyền", "Xanh Navy", "Cam Vũ Trụ"]


def test_heading_scoped_colors_win_over_review_widget_noise():
    response = make_response(
        """
        <html><body>
          <section>
            <div>Màu sắc</div>
            <div class="product-variants">
              <button>Xám Bạc</button>
              <button>Đen Tuyền</button>
              <button>Xanh Navy</button>
            </div>
          </section>
          <section class="review-color-tabs">
            <button>Tất cả</button><span>20</span>
            <button>Đánh giá</button><span>18</span>
            <button>Bình luận</button><span>2</span>
          </section>
        </body></html>
        """
    )
    assert FptShopSpider().extract_colors(response) == [
        "Xám Bạc",
        "Đen Tuyền",
        "Xanh Navy",
    ]


def test_fallback_noise_returns_empty_list():
    response = make_response(
        """
        <html><body>
          <div class="review-color-tabs">
            <button>Tất cả</button><span>20</span>
            <button>Đánh giá</button><span>18</span>
            <button>Bình luận</button>
          </div>
          <div class="promotion-color-box">
            <span>Khuyến mãi 1</span><span>22.490.000đ</span>
          </div>
        </body></html>
        """
    )
    assert FptShopSpider().extract_colors(response) == []


def test_invalid_smartwatch_category_is_not_in_pilot_roots():
    assert "https://fptshop.com.vn/dong-ho-thong-minh" not in FptShopSpider.fallback_category_urls
