# Patch FPT listing detection v2 — 2026-08-04

Bản vá này xử lý các trang danh mục/landing FPT có cùng độ sâu URL với trang sản phẩm nên đã lọt qua rule cũ, gồm các mẫu đã quan sát:

- `/may-tinh-bang/kem-ban-phim`
- `/may-tinh-bang/apple-ipad`
- `/may-tinh-xach-tay/gigabyte`
- `/may-tinh-xach-tay/masstel`
- `/may-tinh-bang/redmagic`

## Thay đổi

- Không còn phụ thuộc điều kiện `specifications` rỗng. Bảng giá nhiều model bị nhận diện là catalog table, không phải thông số của một sản phẩm.
- Kết hợp các dấu hiệu: `fallback_selectors`, không giá, không availability, không brand, ảnh `thumb.webp` mặc định, tiêu đề/description marketing và thiếu model cụ thể.
- Kiểm tra ngay trong spider trước khi tạo `ProductItem`; trang listing được xuất dưới dạng `crawl_error:not_product_page` thay vì đi vào MongoDB/Elasticsearch.
- `ValidateProductPipeline` vẫn giữ lớp bảo vệ thứ hai.
- Bổ sung test cho toàn bộ năm mẫu lỗi và test chống false-positive cho sản phẩm thật tạm hết hàng.

## Sau khi cập nhật

Dọn các bản ghi cũ đã lưu nhầm:

```powershell
python scripts\remove_non_product_records.py --source fptshop
python scripts\remove_non_product_records.py --source fptshop --apply
```

Sau đó crawl lại FPT pilot.
