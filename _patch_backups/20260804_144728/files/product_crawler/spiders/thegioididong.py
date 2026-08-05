from product_crawler.spiders.sitemap_base import RecursiveSitemapProductSpider
from product_crawler.utils.jsonld import additional_properties
from product_crawler.utils.text import clean_text


class TheGioiDiDongSpider(RecursiveSitemapProductSpider):
    name = "thegioididong"
    source_name = "thegioididong"
    local_schema_name = "TGDD_Product"
    local_aliases = {
        "title": "name", "price": "price_online", "original_price": "price_market",
        "brand": "brand", "category": "category_slug", "availability": "stock_state",
        "currency": "currency", "specifications": "parameter_list", "colors": "color_variants",
        "images": "product_images", "description": "article_description",
    }
    allowed_domains = ["thegioididong.com", "www.thegioididong.com"]
    sitemap_roots = ("https://www.thegioididong.com/newsitemap/sitemap-product",)
    sitemap_follow_patterns = ("sitemap-product",)
    fallback_category_urls = (
        "https://www.thegioididong.com/dtdd",
        "https://www.thegioididong.com/laptop",
        "https://www.thegioididong.com/may-tinh-bang",
        "https://www.thegioididong.com/dong-ho-thong-minh",
    )
    product_url_patterns = (
        r"thegioididong\.com/dtdd/[^/?#]+/?$",
        r"thegioididong\.com/laptop/[^/?#]+/?$",
        r"thegioididong\.com/may-tinh-bang/[^/?#]+/?$",
        r"thegioididong\.com/dong-ho-thong-minh/[^/?#]+/?$",
    )
    product_id_patterns = (r"/([^/]+)$",)
    verified_product_urls = (
        "https://www.thegioididong.com/dtdd/iphone-16",
    )

    custom_settings = {
        "DOWNLOAD_DELAY": 2.0,
        "CONCURRENT_REQUESTS_PER_DOMAIN": 1,
        "AUTOTHROTTLE_TARGET_CONCURRENCY": 0.75,
    }
    original_price_selectors = (
        '.box-price-old::text',
        '.price-old::text',
        '[class*="old-price"]::text',
        'del::text',
    )
    color_selectors = (
        '.box03.color a::attr(data-name)',
        '.box03.color a::text',
        '[class*="color"] [data-name]::attr(data-name)',
    )
    image_selectors = RecursiveSitemapProductSpider.image_selectors + (
        '.detail-slider img::attr(src)',
        '.detail-slider img::attr(data-src)',
        '.owl-carousel img::attr(src)',
    )
    description_selectors = RecursiveSitemapProductSpider.description_selectors + (
        '.content-article *::text',
        '.article-content *::text',
    )
    spec_row_selectors = (
        (
            '.parameter__list li',
            '.parameter__name::text, .ctLeft::text',
            '.parameter__value *::text, .ctRight *::text',
        ),
    )

    def extract_specs(self, response, product_schema: dict | None) -> dict[str, str]:
        """Read only the first main TGDD specification list.

        TGDD pages may embed hidden comparison tables and related-product
        parameters. Scanning every table mixes iPhone 16, iPhone 16e and other
        variants into one record.
        """
        specs: dict[str, str] = {}
        for raw_key, raw_value in additional_properties(product_schema or {}).items():
            key = (clean_text(raw_key) or "").rstrip(":").strip()
            value = (clean_text(raw_value) or "").strip()
            if self.is_valid_spec_pair(key, value):
                specs[key] = value

        containers = response.css('.parameter__list')
        if not containers:
            return super().extract_specs(response, product_schema)

        for row in containers[0].css('li'):
            key = (
                clean_text(row.css('.parameter__name::text, .ctLeft::text').getall())
                or ""
            ).rstrip(":").strip()
            value = (
                clean_text(
                    row.css('.parameter__value *::text, .ctRight *::text').getall()
                )
                or ""
            ).strip()
            if self.is_valid_spec_pair(key, value):
                specs.setdefault(key, value)
        return specs
