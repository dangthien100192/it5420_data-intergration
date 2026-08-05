# Sửa smoke test trên Scrapy 2.17+

## Nguyên nhân

Scrapy 2.17 đã loại bỏ `Spider.start_requests()` và không còn gọi phương thức này.
Project cũ chỉ định nghĩa `start_requests()`, vì vậy spider mở rồi đóng ngay, không có
`downloader/request_count` và không tạo item.

## Thay đổi

- Mỗi spider có `async def start()` cho Scrapy 2.13+ và giữ `start_requests()` để tương thích Scrapy cũ.
- Smoke test dùng URL sản phẩm đã xác minh thay vì phụ thuộc sitemap/danh mục.
- `scrapy-playwright` chỉ được kích hoạt khi `ENABLE_PLAYWRIGHT=1`, tránh tạo event-loop phụ khi không dùng.
- Smoke test mặc định tắt Playwright và hiển thị cả stdout/stderr.

## Chạy

```powershell
python -m pip install -e .
python scripts\smoke_test_all.py
```

Kiểm tra riêng một spider:

```powershell
python -m scrapy crawl fptshop -a smoke_test=1 -a max_products=1 -s LOG_LEVEL=DEBUG -O output\fpt-smoke.jsonl
```

Crawl danh mục Viettel Store có Playwright:

```powershell
$env:ENABLE_PLAYWRIGHT="1"
$env:VIETTEL_USE_PLAYWRIGHT="1"
playwright install chromium
python -m scrapy crawl viettelstore -a categories=phone -a max_products=10 -O output\viettel.jsonl
```
