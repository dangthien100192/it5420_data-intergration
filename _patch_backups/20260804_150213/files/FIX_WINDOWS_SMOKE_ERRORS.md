# Sửa lỗi smoke test trên Windows

Log ngày 2026-07-29 cho thấy request tới các website đã thành công (HTTP 200), nhưng spider dừng trong bước parse vì hai lỗi tương thích môi trường.

## 1. ZoneInfoNotFoundError

Windows không luôn kèm cơ sở dữ liệu múi giờ IANA. Project đã:

- thêm `tzdata` vào `requirements.txt`;
- thêm fallback cố định UTC+07:00 trong `BaseProductSpider.vietnam_timezone()`;
- giữ tên múi giờ `Asia/Ho_Chi_Minh` khi `tzdata` khả dụng.

Cài lại dependency:

```powershell
python -m pip install -r requirements.txt
```

## 2. SelectorSyntaxError với `[aria-label*=\"breadcrumb\" i]`

Parsel/cssselect không hỗ trợ cờ CSS4 `i` trong attribute selector. Project đã thay bằng XPath dùng `translate()` để so sánh không phân biệt hoa thường, sau đó fallback về `.breadcrumb` và `.breadcrumbs`.

## Kiểm tra

```powershell
python -m pytest -q
python scripts\smoke_test_all.py
```

Sau khi sửa, log phải có `item_scraped_count` hoặc ít nhất không còn `ZoneInfoNotFoundError` và `SelectorSyntaxError`.
