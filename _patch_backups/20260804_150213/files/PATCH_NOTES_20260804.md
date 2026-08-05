# Patch 2026-08-04

Các file đã sửa:

- `product_crawler/utils/text.py`
  - Không nối nhiều giá HTML thành một số cực lớn.
  - Giới hạn giá hợp lệ và loại số vượt giới hạn.
  - Chọn `original_price` gần nhất và lớn hơn giá hiện tại.
- `product_crawler/spiders/base_product.py`
  - Chống lỗi `None.rstrip()` khi dòng thông số thiếu key/value.
  - Tách từng node khi đọc giá.
  - Lọc ảnh bình luận/logo hỗ trợ.
- `product_crawler/spiders/thegioididong.py`
  - Chỉ đọc danh sách thông số chính đầu tiên, tránh trộn thông số sản phẩm khác.
- `product_crawler/pipelines.py`
  - Đồng bộ giá đã làm sạch xuống local schema trước GLAV mapping.
  - Bảo vệ số nguyên BSON int64.
  - Dùng lại index có cùng key pattern dù khác tên.
  - Kiểm tra MongoDB bằng ping và cấu hình timeout/fail-on-error.
- `product_crawler/settings.py`
  - Thêm timeout và `MONGO_FAIL_ON_ERROR`.
- `scripts/init_mongo.py`
  - Tạo index idempotent, không xung đột tên index.
- `.env.example`
  - Mẫu MongoDB từ xa có username/password và `authSource`.

Kiểm tra đã chạy:

- `python -m py_compile` cho toàn bộ file Python đã sửa: đạt.
- `tests/test_text_prices.py`: 4/4 đạt.
- Các test cần Scrapy/itemadapter không chạy được trong môi trường đóng gói hiện tại vì thiếu dependency hệ thống; project của người dùng đã có các dependency này trong `.venv`.
