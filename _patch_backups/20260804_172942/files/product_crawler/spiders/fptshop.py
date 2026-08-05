import scrapy

from product_crawler.items import CrawlErrorItem
from product_crawler.spiders.sitemap_base import RecursiveSitemapProductSpider
from product_crawler.utils.product_page import (
    is_fptshop_listing_url,
    is_fptshop_product_candidate_url,
)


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
    fallback_category_urls = (
        "https://fptshop.com.vn/dien-thoai",
        "https://fptshop.com.vn/may-tinh-xach-tay",
        "https://fptshop.com.vn/may-tinh-bang",
        "https://fptshop.com.vn/dong-ho-thong-minh",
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
    color_selectors = (
        # Chỉ ưu tiên các phần tử có dấu hiệu là biến thể màu.
        '[class*="color"] [data-color]::attr(data-color)',
        '[class*="color"] [aria-label]::attr(aria-label)',
        '[class*="color"] [title]::attr(title)',
        '[class*="color"] button::text',
        '[class*="color"] label::text',
        '[class*="color"] span::text',
    )

    invalid_color_phrases = (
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

    def extract_colors(self, response) -> list[str]:
        """Lấy biến thể màu và loại nội dung giao nhận bị selector quét nhầm."""
        values = super().extract_colors(response)
        colors: list[str] = []

        for value in values:
            normalized = " ".join(value.split()).strip()
            lowered = normalized.casefold()

            if not normalized:
                continue
            if len(normalized) > 40:
                continue
            if any(phrase in lowered for phrase in self.invalid_color_phrases):
                continue

            colors.append(normalized)

        return list(dict.fromkeys(colors))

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
