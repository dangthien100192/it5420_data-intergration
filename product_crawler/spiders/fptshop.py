import re

import scrapy

from product_crawler.items import CrawlErrorItem
from product_crawler.spiders.sitemap_base import RecursiveSitemapProductSpider
from product_crawler.utils.product_page import (
    is_fptshop_listing_url,
    is_fptshop_product_candidate_url,
)


_COLOR_WS_RE = re.compile(r"\s+")
_PRICE_LIKE_RE = re.compile(
    r"(?:\d[\d.,\s]*\s*(?:đ|₫|vnd))|(?:\b\d{1,2}/\d{1,2}\b)|(?:\b\d+\s*%\b)",
    re.IGNORECASE,
)
_DIGITS_ONLY_RE = re.compile(r"^[\d\s.,+\-]+$")

# Exact UI labels that appeared in FPT review/promotion widgets and must never
# be treated as product colours.
_INVALID_COLOR_EXACT = {
    "tất cả",
    "đánh giá",
    "bình luận",
    "có hình ảnh",
    "xem thêm",
    "ưu đãi",
    "nổi bật",
    "thông số",
    "so sánh",
}

_INVALID_COLOR_PHRASES = (
    "giao hàng",
    "giao tận nơi",
    "nhận tại",
    "cửa hàng",
    "có hàng",
    "xem tất cả",
    "mua ngay",
    "trả góp",
    "thanh toán",
    "chọn địa chỉ",
    "chọn khu vực",
    "khuyến mãi",
    "giảm ngay",
    "giảm thêm",
    "áp dụng đến",
    "tặng bảo hiểm",
    "tặng phiếu",
    "tặng thêm",
    "quà tặng",
    "mua kèm",
    "tiết kiệm",
    "bảo hành",
)


def clean_fpt_color_values(values) -> list[str]:
    """Return only plausible colour labels from noisy FPT UI text.

    FPT product pages reuse CSS class names containing ``color`` in review,
    promotion and navigation widgets.  Consequently a broad selector may
    return review counters (``Tất cả``, ``20``, ``Đánh giá``) or promotion
    text/prices instead of colour variants.  This function is deliberately
    conservative: an empty list is preferable to false variant data because
    colours are propagated to GLAV lineage and ML features.
    """

    colors: list[str] = []
    seen: set[str] = set()

    for raw_value in values or []:
        normalized = _COLOR_WS_RE.sub(" ", str(raw_value)).strip(" \t\r\n:,-")
        if not normalized:
            continue

        lowered = normalized.casefold()
        if lowered in _INVALID_COLOR_EXACT:
            continue
        if any(phrase in lowered for phrase in _INVALID_COLOR_PHRASES):
            continue
        if _DIGITS_ONLY_RE.fullmatch(normalized):
            continue
        if _PRICE_LIKE_RE.search(normalized):
            continue
        if len(normalized) > 36:
            continue
        if not any(character.isalpha() for character in normalized):
            continue
        if lowered in seen:
            continue

        seen.add(lowered)
        colors.append(normalized)

    return colors


class FptShopSpider(RecursiveSitemapProductSpider):
    name = "fptshop"
    source_name = "fptshop"
    local_schema_name = "FPT_ProductDetail"
    local_aliases = {
        "title": "product_title", "price": "current_price", "original_price": "old_price",
        "brand": "brand_label", "category": "breadcrumb_category", "availability": "availability_text",
        "currency": "currency_code", "specifications": "spec_table", "colors": "variant_colors",
        "images": "image_gallery", "description": "description_text",
    }
    allowed_domains = ["fptshop.com.vn", "www.fptshop.com.vn"]
    sitemap_roots = ("https://fptshop.com.vn/sitemap.xml",)
    sitemap_follow_patterns = ("product", "sitemap")

    # The former /dong-ho-thong-minh category now returns HTTP 404.  Product
    # URLs from that family can still be discovered by the sitemap during a
    # full crawl, but the invalid category must not create a pilot crawl error.
    fallback_category_urls = (
        "https://fptshop.com.vn/dien-thoai",
        "https://fptshop.com.vn/may-tinh-xach-tay",
        "https://fptshop.com.vn/may-tinh-bang",
    )
    product_url_patterns = (
        r"fptshop\.com\.vn/dien-thoai/[^/?#]+/?$",
        r"fptshop\.com\.vn/(?:may-tinh-xach-tay|laptop)/[^/?#]+/?$",
        r"fptshop\.com\.vn/may-tinh-bang/[^/?#]+/?$",
        r"fptshop\.com\.vn/dong-ho-thong-minh/[^/?#]+/?$",
    )
    product_id_patterns = (r"/([^/]+)$",)
    verified_product_urls = (
        "https://fptshop.com.vn/dien-thoai/oppo-reno16-f",
    )

    original_price_selectors = (
        '.price-old::text',
        '.st-price__old::text',
        '[class*="old-price"]::text',
        'del::text',
    )
    brand_selectors = (
        '[class*="brand"] a::text',
        '[class*="brand"]::text',
    )

    # Keep these as a fallback only.  ``extract_colors`` first tries a
    # heading-scoped XPath around the exact "Màu sắc" product section.
    color_selectors = (
        '[class*="color"] [data-color]::attr(data-color)',
        '[class*="color"] [aria-label]::attr(aria-label)',
        '[class*="color"] [title]::attr(title)',
        '[class*="color"] button::text',
        '[class*="color"] label::text',
        '[class*="color"] span::text',
    )

    def _initial_requests(self):
        """Use category discovery for bounded pilot crawls.

        The FPT sitemap contains both detail URLs and many brand/category
        landing URLs with the same path depth.  For ``max_products`` runs,
        starting from category pages gives product-card links first and avoids
        consuming the pilot request budget on taxonomy URLs.  Full crawls keep
        using the recursive sitemap.
        """

        if self.smoke_test:
            yield from super()._initial_requests()
            return

        if self.max_products:
            self.logger.info(
                "Pilot crawl: discovering FPT product links from %d category page(s)",
                len(self.fallback_category_urls),
            )
            for url in self.fallback_category_urls:
                yield scrapy.Request(
                    url,
                    callback=self.parse_category,
                    errback=self.errback,
                    dont_filter=True,
                )
            return

        yield from super()._initial_requests()

    def is_product_url(self, url: str) -> bool:
        """Reject brand/category URLs before they consume product requests."""

        return (
            super().is_product_url(url)
            and is_fptshop_product_candidate_url(url)
        )

    def parse_product(self, response, **kwargs):
        """Final URL-level guard before the content-based product detector."""

        if is_fptshop_listing_url(response.url):
            yield CrawlErrorItem(
                record_type="crawl_error",
                source=self.source_name,
                url=response.url,
                error_type="not_product_page",
                message="FPT category/brand URL was skipped before product extraction",
                status_code=response.status,
                crawl_time=self.now_iso(),
            )
            return

        yield from super().parse_product(response, **kwargs)

    @staticmethod
    def _heading_scoped_color_values(response) -> list[str]:
        """Extract values only from the control immediately after 'Màu sắc'.

        FPT currently renders the real variant labels next to an exact
        ``Màu sắc`` heading.  Restricting extraction to its immediate sibling
        avoids similarly named CSS classes in the review and promotion areas.
        The broad CSS selectors remain a fallback because markup can differ
        between product families.
        """

        xpath_queries = (
            # Typical: <label>Màu sắc</label><div>...buttons...</div>
            "//*[normalize-space(.)='Màu sắc']/following-sibling::*[1]"
            "//*[@data-color]/@data-color",
            "//*[normalize-space(.)='Màu sắc']/following-sibling::*[1]"
            "//*[@aria-label]/@aria-label",
            "//*[normalize-space(.)='Màu sắc']/following-sibling::*[1]"
            "//*[@title]/@title",
            "//*[normalize-space(.)='Màu sắc']/following-sibling::*[1]"
            "//*[self::button or self::label]//text()",
            # Typical: heading and controls share one compact parent.
            "//*[normalize-space(.)='Màu sắc']/parent::*"
            "/*[position() > 1 and position() <= 6]"
            "//*[self::button or self::label]//text()",
            "//*[normalize-space(.)='Màu sắc']/parent::*"
            "/*[position() > 1 and position() <= 6]/@title",
        )

        values: list[str] = []
        for query in xpath_queries:
            values.extend(response.xpath(query).getall())
        return values

    def extract_colors(self, response) -> list[str]:
        """Extract true colour variants and reject review/promotion text."""

        scoped_values = self._heading_scoped_color_values(response)
        scoped_colors = clean_fpt_color_values(scoped_values)
        if scoped_colors:
            return scoped_colors

        # Conservative fallback for product layouts where the heading-scoped
        # structure is unavailable.  Returning [] is safer than contaminating
        # Variant.colors, integrated lineage and training features.
        return clean_fpt_color_values(super().extract_colors(response))

    image_selectors = RecursiveSitemapProductSpider.image_selectors + (
        '.st-slider img::attr(src)',
        '.st-slider img::attr(data-src)',
        '[class*="gallery"] img::attr(src)',
        '[class*="gallery"] img::attr(data-src)',
    )
    description_selectors = RecursiveSitemapProductSpider.description_selectors + (
        '.st-pd-content *::text',
        '[class*="product-description"] *::text',
    )
    spec_row_selectors = (
        ('.st-pd-table tr', 'td:first-child *::text, td:first-child::text', 'td:last-child *::text, td:last-child::text'),
        ('[class*="technical"] table tr', 'th *::text, td:first-child *::text', 'td:last-child *::text, td:last-child::text'),
        ('table tr', 'th *::text, th::text', 'td:last-child *::text, td:last-child::text'),
    )
