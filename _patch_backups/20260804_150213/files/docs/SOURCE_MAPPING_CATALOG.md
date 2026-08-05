# Danh mục ánh xạ thuộc tính nguồn

| Khái niệm toàn cục | Viettel Store | FPT Shop | Thế Giới Di Động | CellphoneS | Phép chuyển đổi |
|---|---|---|---|---|---|
| Product.display_name | product_name | product_title | name | product_name | làm sạch khoảng trắng |
| Product.name | product_name | product_title | name | product_name | chuẩn hóa tên, bỏ cụm quảng cáo |
| Product.brand | manufacturer | brand_label | brand | brand_name | từ điển alias thương hiệu |
| Product.category | category_name | breadcrumb_category | category_slug | catalog_category | từ điển danh mục |
| Offer.price | sale_price | current_price | price_online | special_price | chuỗi tiền tệ → số nguyên VND |
| Offer.list_price | list_price | old_price | price_market | regular_price | chuỗi tiền tệ → số nguyên VND |
| Variant.colors | colour_options | variant_colors | color_variants | linked_colors | danh sách duy nhất |
| Specification.raw | technical_parameters | spec_table | parameter_list | technical_info | giữ nguyên cặp key-value trước schema matching |
| Product.images | images | image_gallery | product_images | gallery_images | chuẩn hóa URL, loại trùng |

Bảng này là catalog mức khái niệm. Chi tiết máy đọc được nằm trong `config/mappings/`.
