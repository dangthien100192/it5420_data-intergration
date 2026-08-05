import logging
import re

import scrapy
from scrapy_playwright.page import PageMethod

from product_crawler.items import CrawlErrorItem
from product_crawler.spiders.base_product import BaseProductSpider
from product_crawler.utils.text import normalize_url


async def expand_viettel_listing(page, max_clicks: int = 100):
    """Mở rộng danh sách bằng các nút công khai 'Xem thêm'."""
    logger = logging.getLogger(__name__)

    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(1000)

    consent_selectors = (
        'button:has-text("ĐỒNG Ý")',
        'button:has-text("Đồng ý")',
        'a:has-text("ĐỒNG Ý")',
        'a:has-text("Đồng ý")',
        'text="ĐỒNG Ý"',
    )

    for selector in consent_selectors:
        try:
            locator = page.locator(selector)
            if await locator.count() == 0:
                continue

            candidate = locator.last
            if await candidate.is_visible():
                await candidate.click(timeout=3000)
                await page.wait_for_timeout(500)
                logger.info(
                    "ViettelStore: đã đóng hộp đồng ý bằng selector %s",
                    selector,
                )
                break
        except Exception as exc:
            logger.debug(
                "ViettelStore: không thể đóng hộp đồng ý bằng selector %s: %s",
                selector,
                exc,
            )

    load_more_selectors = (
        'button:has-text("Xem thêm sản phẩm")',
        'a:has-text("Xem thêm sản phẩm")',
        'text="Xem thêm sản phẩm"',
        '[class*="load-more"]',
        '[class*="loadmore"]',
        '[class*="view-more"]',
        '[class*="viewmore"]',
        'button:has-text("Xem thêm")',
        'a:has-text("Xem thêm")',
    )

    product_link_selector = 'a[href*="-pid"][href*=".html"]'

    previous_count = await page.locator(product_link_selector).count()
    logger.info(
        "ViettelStore Playwright: số liên kết trước khi mở rộng: %d",
        previous_count,
    )

    for click_index in range(1, max_clicks + 1):
        await page.evaluate(
            "window.scrollTo(0, document.body.scrollHeight)"
        )
        await page.wait_for_timeout(800)

        clicked = False

        for selector in load_more_selectors:
            try:
                locator = page.locator(selector)
                count = await locator.count()
                if count == 0:
                    continue

                candidate = locator.last
                if not await candidate.is_visible():
                    continue

                await candidate.scroll_into_view_if_needed()

                try:
                    await candidate.click(timeout=5000)
                except Exception:
                    # Trường hợp phần tử con chứa chữ nhưng phần tử cha mới có
                    # sự kiện click.
                    await candidate.evaluate(
                        """element => {
                            const target = element.closest(
                                'button, a, [role="button"], div'
                            );
                            if (target) target.click();
                        }"""
                    )

                clicked = True
                logger.info(
                    "ViettelStore Playwright: đã click lần %d bằng %s",
                    click_index,
                    selector,
                )
                break

            except Exception as exc:
                logger.warning(
                    "ViettelStore Playwright: click lần %d bằng %s lỗi: %s",
                    click_index,
                    selector,
                    exc,
                )

        if not clicked:
            logger.info(
                "ViettelStore Playwright: không còn nút Xem thêm sau %d lần",
                click_index - 1,
            )
            break

        new_count = previous_count

        for _ in range(20):
            await page.wait_for_timeout(500)
            new_count = await page.locator(product_link_selector).count()
            if new_count > previous_count:
                break

        logger.info(
            "ViettelStore Playwright: lần %d, liên kết %d -> %d",
            click_index,
            previous_count,
            new_count,
        )

        if new_count <= previous_count:
            logger.warning(
                "ViettelStore Playwright: danh sách không tăng sau click; dừng"
            )
            break

        previous_count = new_count

    logger.info(
        "ViettelStore Playwright: hoàn tất với %d liên kết sản phẩm",
        previous_count,
    )

    return page.url


class ViettelStoreSpider(BaseProductSpider):
    name = "viettelstore"
    source_name = "viettelstore"
    local_schema_name = "VTS_ProductPage"

    # Cấu hình ngay trong spider để bảo đảm request có meta playwright
    # thực sự được Scrapy Playwright xử lý.
    custom_settings = {
        "DOWNLOAD_HANDLERS": {
            "http": (
                "scrapy_playwright.handler."
                "ScrapyPlaywrightDownloadHandler"
            ),
            "https": (
                "scrapy_playwright.handler."
                "ScrapyPlaywrightDownloadHandler"
            ),
        },
        "TWISTED_REACTOR": (
            "twisted.internet.asyncioreactor."
            "AsyncioSelectorReactor"
        ),
        "PLAYWRIGHT_BROWSER_TYPE": "chromium",
        "PLAYWRIGHT_LAUNCH_OPTIONS": {
            "headless": True,
        },
    }

    local_aliases = {
        "title": "product_name",
        "price": "sale_price",
        "original_price": "list_price",
        "brand": "manufacturer",
        "category": "category_name",
        "availability": "stock_status",
        "currency": "currency",
        "specifications": "technical_parameters",
        "colors": "colour_options",
        "images": "images",
        "description": "description",
    }

    allowed_domains = [
        "viettelstore.vn",
        "www.viettelstore.vn",
    ]

    category_urls = {
        "phone": "https://viettelstore.vn/dien-thoai",
        "laptop": "https://viettelstore.vn/laptop",
        "tablet": "https://viettelstore.vn/may-tinh-bang",
        "watch": (
            "https://viettelstore.vn/"
            "dong-ho-thong-minh-cid010005023.html"
        ),
    }

    product_url_patterns = (
        r"viettelstore\.vn/[^?#]+-pid\d+\.html$",
    )
    product_id_patterns = (
        r"-pid(\d+)\.html$",
    )

    verified_product_urls = (
        "https://viettelstore.vn/dien-thoai/"
        "iphone-16-pro-max-pid339630.html",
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
        (
            '.tbl-tskt tr',
            'td:first-child *::text, th *::text',
            'td:last-child *::text',
        ),
        (
            '[class*="specification"] table tr',
            'td:first-child *::text, th *::text',
            'td:last-child *::text',
        ),
        (
            '[class*="parameter"] li',
            'span:first-child::text, div:first-child::text',
            'span:last-child::text, div:last-child *::text',
        ),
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

        use_playwright = self.settings.getbool(
            "VIETTEL_USE_PLAYWRIGHT",
            True,
        )
        max_clicks = self.settings.getint(
            "VIETTEL_MAX_LOAD_MORE",
            100,
        )

        self.logger.info(
            "ViettelStore: Playwright=%s, max_clicks=%d",
            use_playwright,
            max_clicks,
        )

        selected = (
            self.requested_categories
            or set(self.category_urls)
        )

        for category, url in self.category_urls.items():
            if category not in selected:
                continue

            meta = {
                "category": category,
            }

            if use_playwright:
                meta.update({
                    "playwright": True,
                    "playwright_page_methods": [
                        PageMethod(
                            expand_viettel_listing,
                            max_clicks=max_clicks,
                        ),
                    ],
                })

            yield scrapy.Request(
                url,
                callback=self.parse_category,
                errback=self.errback,
                meta=meta,
                dont_filter=True,
            )

    async def start(self):
        """Scrapy 2.13+ entry point."""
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

        links = list(dict.fromkeys(links))

        self.logger.info(
            "Danh mục %s (%s) tìm thấy %d URL sản phẩm",
            response.url,
            response.meta.get("category"),
            len(links),
        )

        for url in links:
            request = self.product_request(url)
            if request:
                yield request

        if not links:
            yield CrawlErrorItem(
                record_type="crawl_error",
                source=self.source_name,
                url=response.url,
                error_type="no_product_links",
                message=(
                    "Không tìm thấy URL dạng -pid<ID>.html; "
                    "kiểm tra log Playwright và DOM danh mục"
                ),
                status_code=response.status,
                crawl_time=self.now_iso(),
            )
