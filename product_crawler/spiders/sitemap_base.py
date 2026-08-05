import gzip
import re
from urllib.parse import urlsplit

import scrapy
from scrapy.utils.sitemap import Sitemap

from product_crawler.items import CrawlErrorItem
from product_crawler.spiders.base_product import BaseProductSpider
from product_crawler.utils.text import clean_text, normalize_url


class RecursiveSitemapProductSpider(BaseProductSpider):
    sitemap_roots: tuple[str, ...] = ()
    fallback_category_urls: tuple[str, ...] = ()
    sitemap_follow_patterns: tuple[str, ...] = ("sitemap", "product")
    max_sitemaps = 500

    def _initial_requests(self):
        if self.smoke_test:
            self.logger.info(
                "Smoke test: using %d verified product URL(s) for %s",
                len(self.verified_product_urls),
                self.name,
            )
            yield from self.smoke_test_requests()
            return

        for url in self.sitemap_roots:
            yield scrapy.Request(
                url,
                callback=self.parse_sitemap,
                errback=self.sitemap_errback,
                meta={"is_sitemap_root": True},
                dont_filter=True,
            )

    async def start(self):
        """Scrapy 2.13+ entry point; required by Scrapy 2.17+."""
        for request in self._initial_requests():
            yield request

    def start_requests(self):
        """Compatibility entry point for Scrapy 2.12 and earlier."""
        yield from self._initial_requests()

    def sitemap_errback(self, failure):
        yield from self.errback(failure)
        if failure.request.meta.get("is_sitemap_root"):
            yield from self.fallback_requests()

    def fallback_requests(self):
        for url in self.fallback_category_urls:
            yield scrapy.Request(url, callback=self.parse_category, errback=self.errback, dont_filter=True)

    def should_follow_sitemap(self, url: str) -> bool:
        lower = url.lower()
        return any(pattern.lower() in lower for pattern in self.sitemap_follow_patterns)

    def _sitemap_body(self, response) -> bytes:
        body = response.body
        if body[:2] == b"\x1f\x8b" or response.url.endswith(".gz"):
            try:
                return gzip.decompress(body)
            except OSError:
                return body
        return body

    def parse_sitemap(self, response):
        try:
            sitemap = Sitemap(self._sitemap_body(response))
        except Exception as exc:
            self.logger.warning("Invalid sitemap %s: %s", response.url, exc)
            if response.meta.get("is_sitemap_root"):
                yield from self.fallback_requests()
            return

        if sitemap.type == "sitemapindex":
            locations = [
                entry.get("loc") for entry in sitemap
                if entry.get("loc") and self.should_follow_sitemap(entry.get("loc"))
            ]
            locations.sort(
                key=lambda loc: (
                    0 if "product" in loc.lower() else 1,
                    0 if "catalog" in loc.lower() else 1,
                    loc,
                )
            )
            for loc in locations[: self.max_sitemaps]:
                yield scrapy.Request(loc, callback=self.parse_sitemap, errback=self.errback)
            if not locations and response.meta.get("is_sitemap_root"):
                yield from self.fallback_requests()
            return

        for entry in sitemap:
            loc = entry.get("loc")
            if not loc or not self.is_product_url(loc):
                continue
            request = self.product_request(loc)
            if request:
                yield request
            if self.max_products and self.scheduled_product_count >= self.max_products:
                return

    def parse_category(self, response):
        found = 0
        for href in response.css("a::attr(href)").getall():
            url = normalize_url(href, response.url)
            if self.is_product_url(url):
                found += 1
                request = self.product_request(url)
                if request:
                    yield request
        if found == 0:
            yield CrawlErrorItem(
                record_type="crawl_error",
                source=self.source_name,
                url=response.url,
                error_type="no_product_links",
                message="Không tìm thấy liên kết sản phẩm trên trang danh mục fallback",
                status_code=response.status,
                crawl_time=self.now_iso(),
            )
