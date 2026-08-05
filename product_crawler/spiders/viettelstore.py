import re

import scrapy
from scrapy_playwright.page import PageMethod

from product_crawler.items import CrawlErrorItem
from product_crawler.spiders.base_product import BaseProductSpider
from product_crawler.utils.text import normalize_url


async def expand_viettel_listing(page, max_clicks: int = 25):
    """Scroll and click public 'Xem thêm' controls; no anti-bot bypass."""
    selectors = [
        'button:has-text("Xem thêm sản phẩm")',
        'a:has-text("Xem thêm sản phẩm")',
        'button:has-text("Xem thêm")',
    ]
    for _ in range(max_clicks):
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(700)
        clicked = False
        for selector in selectors:
            locator = page.locator(selector)
            count = await locator.count()
            if count == 0:
                continue
            candidate = locator.last
            try:
                if await candidate.is_visible() and await candidate.is_enabled():
                    await candidate.click(timeout=3000)
                    await page.wait_for_timeout(1200)
                    clicked = True
                    break
            except Exception:
                continue
        if not clicked:
            break
    return page.url


class ViettelStoreSpider(BaseProductSpider):
    name = "viettelstore"
    source_name = "viettelstore"
    local_schema_name = "VTS_ProductPage"
    local_aliases = {
        "title": "product_name", "price": "sale_price", "original_price": "list_price",
        "brand": "manufacturer", "category": "category_name", "availability": "stock_status",
        "currency": "currency", "specifications": "technical_parameters", "colors": "colour_options",
        "images": "images", "description": "description",
    }
    allowed_domains = ["viettelstore.vn", "www.viettelstore.vn"]
    category_urls = {
        "phone": "https://viettelstore.vn/dien-thoai",
        "laptop": "https://viettelstore.vn/laptop",
        "tablet": "https://viettelstore.vn/may-tinh-bang",
        "watch": "https://viettelstore.vn/dong-ho-thong-minh-cid010005023.html",
    }
    product_url_patterns = (r"viettelstore\.vn/[^?#]+-pid\d+\.html$",)
    product_id_patterns = (r"-pid(\d+)\.html$",)
    verified_product_urls = (
        "https://viettelstore.vn/dien-thoai/iphone-16-pro-max-pid339630.html",
    )

    original_price_selectors = (
        '.price-old::text',
        '.old-price::text',
        '[class*="price-old"]::text',
        'del::text',
    )
    brand_selectors = (
        '[class*="brand"] a::text',
        '[class*="brand"]::text',
    )
    color_selectors = (
        '[class*="color"] [data-name]::attr(data-name)',
        '[class*="color"] a::attr(title)',
        '[class*="color"] span::text',
    )
    image_selectors = BaseProductSpider.image_selectors + (
        '[class*="product-slide"] img::attr(src)',
        '[class*="product-slide"] img::attr(data-src)',
        '[class*="gallery"] img::attr(src)',
    )
    description_selectors = BaseProductSpider.description_selectors + (
        '[class*="product-content"] *::text',
        '[class*="description"] *::text',
    )
    spec_row_selectors = (
        ('.tbl-tskt tr', 'td:first-child *::text, th *::text', 'td:last-child *::text'),
        ('[class*="specification"] table tr', 'td:first-child *::text, th *::text', 'td:last-child *::text'),
        ('[class*="parameter"] li', 'span:first-child::text, div:first-child::text', 'span:last-child::text, div:last-child *::text'),
    )

    def _initial_requests(self):
        if self.smoke_test:
            self.logger.info(
                "Smoke test: using %d verified product URL(s) for %s",
                len(self.verified_product_urls),
                self.name,
            )
            yield from self.smoke_test_requests()
            return

        use_playwright = (
            self.settings.getbool("ENABLE_PLAYWRIGHT")
            and self.settings.getbool("VIETTEL_USE_PLAYWRIGHT")
        )
        max_clicks = self.settings.getint("VIETTEL_MAX_LOAD_MORE")
        selected = self.requested_categories or set(self.category_urls)
        for category, url in self.category_urls.items():
            if category not in selected:
                continue
            meta = {}
            if use_playwright:
                meta = {
                    "playwright": True,
                    "playwright_page_methods": [
                        PageMethod(expand_viettel_listing, max_clicks=max_clicks),
                    ],
                }
            yield scrapy.Request(
                url,
                callback=self.parse_category,
                errback=self.errback,
                meta=meta,
                dont_filter=True,
            )

    async def start(self):
        """Scrapy 2.13+ entry point; required by Scrapy 2.17+."""
        for request in self._initial_requests():
            yield request

    def start_requests(self):
        """Compatibility entry point for Scrapy 2.12 and earlier."""
        yield from self._initial_requests()

    def parse_category(self, response):
        links = []
        for href in response.css("a::attr(href)").getall():
            url = normalize_url(href, response.url)
            if self.is_product_url(url):
                links.append(url)
        for url in dict.fromkeys(links):
            request = self.product_request(url)
            if request:
                yield request
        if not links:
            yield CrawlErrorItem(
                record_type="crawl_error",
                source=self.source_name,
                url=response.url,
                error_type="no_product_links",
                message="Không tìm thấy URL dạng -pid<ID>.html; hãy chạy smoke test và kiểm tra DOM danh mục",
                status_code=response.status,
                crawl_time=self.now_iso(),
            )
