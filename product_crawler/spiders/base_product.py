import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import scrapy

from product_crawler.items import CrawlErrorItem, ProductItem
from product_crawler.utils.jsonld import (
    additional_properties,
    brand_name,
    find_breadcrumbs,
    find_product_schema,
    image_urls,
    offer_values,
)
from product_crawler.utils.product_page import non_product_reasons
from product_crawler.utils.text import (
    choose_original_price,
    clean_text,
    normalize_url,
    parse_price,
    parse_price_candidates,
    stable_hash,
    unique,
)


class BaseProductSpider(scrapy.Spider):
    source_name = "base"
    product_url_patterns: tuple[str, ...] = ()
    product_id_patterns: tuple[str, ...] = ()
    local_schema_name = "GenericProductPage"
    wrapper_version = "2.0"
    local_aliases: dict[str, str] = {
        "title": "product_name", "price": "sale_price", "original_price": "list_price",
        "brand": "manufacturer", "category": "category_name", "availability": "stock_status",
        "currency": "currency", "specifications": "technical_parameters", "colors": "colour_options",
        "images": "images", "description": "description",
    }

    title_selectors: tuple[str, ...] = (
        'meta[property="og:title"]::attr(content)',
        'meta[name="twitter:title"]::attr(content)',
        'h1::text',
        'h1 *::text',
    )
    price_selectors: tuple[str, ...] = (
        'meta[property="product:price:amount"]::attr(content)',
        'meta[itemprop="price"]::attr(content)',
        '[itemprop="price"]::attr(content)',
        '[itemprop="price"]::text',
    )
    original_price_selectors: tuple[str, ...] = ()
    description_selectors: tuple[str, ...] = (
        'meta[property="og:description"]::attr(content)',
        'meta[name="description"]::attr(content)',
    )
    brand_selectors: tuple[str, ...] = ()
    color_selectors: tuple[str, ...] = ()
    image_selectors: tuple[str, ...] = (
        'meta[property="og:image"]::attr(content)',
        '[itemprop="image"]::attr(src)',
        '[itemprop="image"]::attr(content)',
    )
    spec_row_selectors: tuple[tuple[str, str, str], ...] = (
        ('table tr', 'th *::text, th::text, td:first-child *::text, td:first-child::text', 'td:last-child *::text, td:last-child::text'),
    )

    verified_product_urls: tuple[str, ...] = ()

    def __init__(
        self,
        max_products: int | str | None = None,
        categories: str | None = None,
        smoke_test: int | str | bool | None = None,
        *args,
        **kwargs,
    ):
        # Scrapy 2.17 requires every instantiated Spider to have a name.
        # Concrete spiders already declare their own class-level ``name``.
        # This fallback only supports direct BaseProductSpider construction in
        # compatibility/unit tests without registering the base class itself as
        # a crawlable spider in SpiderLoader.
        if not getattr(self, "name", None) and not kwargs.get("name"):
            kwargs["name"] = "base_product_test"

        super().__init__(*args, **kwargs)
        self.max_products = int(max_products) if max_products else None
        self.product_count = 0
        self.scheduled_product_count = 0
        self.requested_categories = {x.strip().lower() for x in categories.split(',')} if categories else None
        self.smoke_test = str(smoke_test or '').strip().lower() in {'1', 'true', 'yes', 'on'}

    def smoke_test_requests(self):
        """Yield direct, verified product pages for extraction smoke tests."""
        for url in self.verified_product_urls:
            request = self.product_request(url, dont_filter=True)
            if request is not None:
                yield request
            if self.max_products and self.scheduled_product_count >= self.max_products:
                return

    @staticmethod
    def vietnam_timezone():
        """Return Vietnam timezone even when Windows has no IANA tz database.

        ``zoneinfo`` on Windows needs the optional ``tzdata`` package.  The
        fixed UTC+07:00 fallback keeps crawling functional if that package is
        missing, while the declared dependency makes the named timezone the
        normal path.
        """
        try:
            return ZoneInfo("Asia/Ho_Chi_Minh")
        except ZoneInfoNotFoundError:
            return timezone(timedelta(hours=7), name="Asia/Ho_Chi_Minh")

    def now_iso(self) -> str:
        return datetime.now(self.vietnam_timezone()).isoformat(timespec="seconds")

    def is_product_url(self, url: str) -> bool:
        clean_url = normalize_url(url)
        return any(re.search(pattern, clean_url, flags=re.I) for pattern in self.product_url_patterns)

    def product_request(self, url: str, **kwargs):
        if self.max_products and self.scheduled_product_count >= self.max_products:
            return None
        self.scheduled_product_count += 1
        return scrapy.Request(
            normalize_url(url),
            callback=self.parse_product,
            errback=self.errback,
            dont_filter=kwargs.pop("dont_filter", False),
            **kwargs,
        )

    def errback(self, failure):
        response = getattr(failure.value, "response", None)
        yield CrawlErrorItem(
            record_type="crawl_error",
            source=self.source_name,
            url=failure.request.url,
            error_type=failure.type.__name__,
            message=clean_text(str(failure.value)),
            status_code=getattr(response, "status", None),
            crawl_time=self.now_iso(),
        )

    @staticmethod
    def first(response, selectors: tuple[str, ...]) -> str | None:
        for selector in selectors:
            values = response.css(selector).getall()
            value = clean_text(values)
            if value:
                return value
        return None

    def extract_product_id(self, response, product_schema: dict | None) -> str:
        if product_schema:
            for key in ("sku", "productID", "mpn", "gtin13", "gtin"):
                value = clean_text(product_schema.get(key))
                if value:
                    return value
        path = urlsplit(response.url).path
        for pattern in self.product_id_patterns:
            match = re.search(pattern, path, flags=re.I)
            if match:
                return match.group(1)
        slug = path.rstrip("/").split("/")[-1]
        return re.sub(r"\.(html?|aspx?)$", "", slug, flags=re.I)

    invalid_spec_fragments: tuple[str, ...] = (
        "điều khoản sử dụng",
        "mời bạn đánh giá",
        "tuyệt vời",
        "rất tốt",
        "bình thường",
        "tạm được",
        "không thích",
        "gửi bằng cách",
        "tên của bạn",
        "điện thoại",
    )

    def is_valid_spec_pair(self, key: Any, value: Any) -> bool:
        key = (clean_text(key) or "").rstrip(":").strip()
        value = (clean_text(value) or "").strip()
        if not key or not value or key == value:
            return False
        if not (2 <= len(key) <= 100 and 1 <= len(value) <= 800):
            return False
        combined = f"{key} {value}".lower()
        if any(fragment in combined for fragment in self.invalid_spec_fragments):
            return False
        # A specification label should not look like a paragraph/form notice.
        if len(key.split()) > 14:
            return False
        return True

    def extract_specs(self, response, product_schema: dict | None) -> dict[str, str]:
        specs: dict[str, str] = {}

        for raw_key, raw_value in additional_properties(product_schema or {}).items():
            key = (clean_text(raw_key) or "").rstrip(":").strip()
            value = (clean_text(raw_value) or "").strip()
            value = clean_text(re.sub(r"<[^>]+>", " ", value)) or ""
            if self.is_valid_spec_pair(key, value):
                specs[key] = value

        for row_selector, key_selector, value_selector in self.spec_row_selectors:
            for row in response.css(row_selector):
                key = (clean_text(row.css(key_selector).getall()) or "").rstrip(":").strip()
                value = (clean_text(row.css(value_selector).getall()) or "").strip()
                value = clean_text(re.sub(r"<[^>]+>", " ", value)) or ""
                if self.is_valid_spec_pair(key, value):
                    specs.setdefault(key, value)
        return specs

    def extract_price(self, response, selectors: tuple[str, ...]) -> int | None:
        """Return the first valid price without concatenating multiple nodes."""
        for selector in selectors:
            for raw_value in response.css(selector).getall():
                price = parse_price(raw_value)
                if price is not None:
                    return price
        return None

    def extract_original_price(
        self,
        response,
        current_price: int | None,
        schema_original_price: Any = None,
    ) -> int | None:
        schema_price = parse_price(schema_original_price)
        if schema_price is not None:
            chosen = choose_original_price([schema_price], current_price)
            if chosen is not None:
                return chosen

        candidates: list[int] = []
        for selector in self.original_price_selectors:
            candidates.extend(parse_price_candidates(response.css(selector).getall()))
        return choose_original_price(candidates, current_price)

    def extract_colors(self, response) -> list[str]:
        values = []
        for selector in self.color_selectors:
            values.extend(response.css(selector).getall())
        cleaned = []
        for value in values:
            value = clean_text(value)
            if value and 1 < len(value) < 80:
                cleaned.append(value)
        return unique(cleaned)

    blocked_image_fragments: tuple[str, ...] = (
        "/comment/",
        "stag-avacomment",
        "logo_support",
        "avatar",
        "review",
        "data:image",
    )

    def is_product_image(self, url: str) -> bool:
        lowered = url.lower()
        return not any(fragment in lowered for fragment in self.blocked_image_fragments)

    def extract_images(self, response, product_schema: dict | None) -> list[str]:
        images = image_urls(product_schema or {})
        for selector in self.image_selectors:
            images.extend(response.css(selector).getall())

        normalized = []
        for raw_url in images:
            if not clean_text(raw_url):
                continue
            url = normalize_url(raw_url, response.url)
            if self.is_product_image(url):
                normalized.append(url)
        return unique(normalized)

    def extract_breadcrumbs(self, response) -> list[str]:
        values = find_breadcrumbs(response)
        if not values:
            # cssselect (used by Parsel/Scrapy) does not support the CSS4
            # case-insensitive attribute flag: [attr*=value i].  XPath with
            # translate() provides the same behavior on all supported versions.
            values = response.xpath(
                '//nav[contains('
                'translate(@aria-label, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", '
                '"abcdefghijklmnopqrstuvwxyz"), "breadcrumb")]'
                '//a//text()'
            ).getall()
        if not values:
            values = response.css(
                '.breadcrumb a::text, .breadcrumb a *::text, '
                '.breadcrumbs a::text, .breadcrumbs a *::text'
            ).getall()
        return unique(clean_text(x) for x in values if clean_text(x))


    def build_local_record(self, extracted: dict[str, Any]) -> dict[str, Any]:
        """Preserve a source-specific local schema before global mapping."""
        local = {}
        for generic_name, local_name in self.local_aliases.items():
            local[local_name] = extracted.get(generic_name)
        return local

    def parse_product(self, response, **kwargs):
        if response.status >= 400:
            yield CrawlErrorItem(
                record_type="crawl_error",
                source=self.source_name,
                url=response.url,
                error_type="http_error",
                message=f"HTTP {response.status}",
                status_code=response.status,
                crawl_time=self.now_iso(),
            )
            return

        schema = find_product_schema(response)
        offers = offer_values(schema or {})
        provenance: dict[str, str] = {}

        title = clean_text((schema or {}).get("name"))
        if title:
            provenance["title"] = "jsonld"
        else:
            title = self.first(response, self.title_selectors)
            provenance["title"] = "meta_or_selector"

        price = parse_price(offers["price"])
        if price is not None:
            provenance["price"] = "jsonld"
        else:
            price = self.extract_price(response, self.price_selectors)
            provenance["price"] = "meta_or_selector"

        original_price = self.extract_original_price(
            response,
            current_price=price,
            schema_original_price=offers["original_price"],
        )

        brand = brand_name(schema or {})
        if not brand:
            brand = self.first(response, self.brand_selectors)
        description = clean_text((schema or {}).get("description")) or self.first(response, self.description_selectors)
        if description:
            description = description[:50000]
        breadcrumbs = self.extract_breadcrumbs(response)
        category = clean_text((schema or {}).get("category"))
        if not category and len(breadcrumbs) >= 2:
            category = breadcrumbs[-2]

        canonical_url = self.first(response, ('link[rel="canonical"]::attr(href)',)) or response.url
        product_id = self.extract_product_id(response, schema)
        specs = self.extract_specs(response, schema)
        images = self.extract_images(response, schema)[:50]
        colors = self.extract_colors(response)

        if not title or (schema is None and not self.is_product_url(response.url)):
            yield CrawlErrorItem(
                record_type="crawl_error",
                source=self.source_name,
                url=response.url,
                error_type="not_product_page",
                message="Không tìm thấy Product JSON-LD hoặc dấu hiệu trang sản phẩm",
                status_code=response.status,
                crawl_time=self.now_iso(),
            )
            return

        extraction_method = "jsonld+fallback" if schema else "fallback_selectors"
        provisional_record = {
            "source": self.source_name,
            "source_product_id": product_id,
            "url": response.url,
            "canonical_url": canonical_url,
            "title": title,
            "brand": brand,
            "price": price,
            "original_price": original_price,
            "availability": offers["availability"],
            "description": description,
            "specifications": specs,
            "images": images,
            "extraction_method": extraction_method,
        }
        reasons = non_product_reasons(provisional_record)
        if reasons:
            yield CrawlErrorItem(
                record_type="crawl_error",
                source=self.source_name,
                url=response.url,
                error_type="not_product_page",
                message=(
                    "Trang danh mục/listing không được lưu như sản phẩm: "
                    + ", ".join(reasons)
                ),
                status_code=response.status,
                crawl_time=self.now_iso(),
            )
            return

        self.product_count += 1
        payload = {
            "title": title,
            "price": price,
            "description": description,
            "specifications": specs,
        }
        extracted = {
            "title": title, "price": price, "original_price": original_price, "brand": brand,
            "category": category, "availability": offers["availability"], "currency": offers["currency"] or "VND",
            "specifications": specs, "colors": colors, "images": images, "description": description,
        }
        item = ProductItem(
            source=self.source_name,
            source_product_id=product_id,
            url=response.url,
            canonical_url=canonical_url,
            title=title,
            category=category,
            brand=brand,
            price=price,
            original_price=original_price,
            currency=offers["currency"] or "VND",
            availability=offers["availability"],
            description=description,
            specifications=specs,
            colors=colors,
            images=images,
            breadcrumbs=breadcrumbs,
            crawl_time=self.now_iso(),
            content_hash=stable_hash(payload),
            extraction_method=extraction_method,
            field_provenance=provenance,
            schema_version="2.0",
            local=self.build_local_record(extracted),
            local_schema_name=self.local_schema_name,
            wrapper_version=self.wrapper_version,
        )
        if self.settings.getbool("SAVE_HTML_SNAPSHOTS"):
            item["raw_html"] = response.text
        yield item
