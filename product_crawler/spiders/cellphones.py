import re
from urllib.parse import urlsplit

from product_crawler.spiders.sitemap_base import RecursiveSitemapProductSpider


class CellphoneSSpider(RecursiveSitemapProductSpider):
    name = "cellphones"
    source_name = "cellphones"
    local_schema_name = "CPS_ProductPage"
    local_aliases = {
        "title": "product_name", "price": "special_price", "original_price": "regular_price",
        "brand": "brand_name", "category": "catalog_category", "availability": "stock_label",
        "currency": "currency_code", "specifications": "technical_info", "colors": "linked_colors",
        "images": "gallery_images", "description": "description_html",
    }
    allowed_domains = ["cellphones.com.vn", "www.cellphones.com.vn"]
    sitemap_roots = ("https://cellphones.com.vn/sitemap/sitemap_index.xml?v=google",)
    sitemap_follow_patterns = ("product",)
    fallback_category_urls = (
        "https://cellphones.com.vn/mobile.html",
        "https://cellphones.com.vn/laptop.html",
        "https://cellphones.com.vn/tablet.html",
        "https://cellphones.com.vn/do-choi-cong-nghe/dong-ho-thong-minh.html",
    )
    product_id_patterns = (r"/([^/]+?)\.html$",)
    verified_product_urls = (
        "https://cellphones.com.vn/iphone-16-256gb.html",
    )
    excluded_prefixes = (
        "/sforum/", "/checkout/", "/customer/", "/catalogsearch/", "/so-sanh/",
        "/tin-tuc/", "/khuyen-mai/", "/lapi/", "/ltpg/", "/ltpextra/",
    )

    def is_product_url(self, url: str) -> bool:
        path = urlsplit(url).path.lower()
        if not path.endswith(".html"):
            return False
        if any(path.startswith(prefix) for prefix in self.excluded_prefixes):
            return False
        # Category pages are explicitly excluded; remaining .html URLs are validated again by Product JSON-LD/title.
        category_pages = {
            "/mobile.html", "/laptop.html", "/tablet.html", "/phu-kien.html",
            "/do-choi-cong-nghe.html", "/hang-cu.html",
        }
        return path not in category_pages

    original_price_selectors = (
        '.product__price--through::text',
        '.old-price::text',
        '[class*="price-through"]::text',
        'del::text',
    )
    brand_selectors = (
        '[class*="brand"] a::text',
        '[class*="brand"]::text',
    )
    color_selectors = (
        '.list-linked a::attr(title)',
        '[class*="color"] [data-name]::attr(data-name)',
        '[class*="color"] a::text',
    )
    image_selectors = RecursiveSitemapProductSpider.image_selectors + (
        '.gallery-product-detail img::attr(src)',
        '.gallery-product-detail img::attr(data-src)',
        '[class*="gallery"] img::attr(src)',
        '[class*="gallery"] img::attr(data-src)',
    )
    description_selectors = RecursiveSitemapProductSpider.description_selectors + (
        '.ksp-content *::text',
        '.product-description *::text',
        '[class*="description"] *::text',
    )
    spec_row_selectors = (
        ('.technical-content-item', '.technical-content-item-title::text, p:first-child::text', '.technical-content-item-value *::text, div:last-child *::text'),
        ('.box-content__technical-info li', 'p:first-child::text, div:first-child::text', 'div:last-child *::text, p:last-child::text'),
        ('[class*="technical"] table tr', 'th *::text, td:first-child *::text', 'td:last-child *::text'),
        ('table tr', 'th *::text, td:first-child *::text', 'td:last-child *::text'),
    )
