from product_crawler.spiders.sitemap_base import RecursiveSitemapProductSpider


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

        # Hàm cha đã loại trùng; giữ dict.fromkeys để an toàn sau chuẩn hóa.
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
