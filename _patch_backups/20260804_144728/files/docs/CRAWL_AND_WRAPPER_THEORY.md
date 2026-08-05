# Crawl và wrapper theo lý thuyết tích hợp dữ liệu

- URL được khám phá từ sitemap khi có thể; trang danh mục là fallback.
- Wrapper ưu tiên JSON-LD, sau đó metadata và selector nguồn.
- Mỗi nguồn có selector riêng và tạo lược đồ cục bộ riêng.
- Snapshot, `content_hash`, `wrapper_version`, URL và thời điểm crawl được lưu để kiểm tra wrapper drift.
- Không dùng Playwright nếu dữ liệu có sẵn trong HTML/API; Playwright chỉ xử lý nội dung JavaScript công khai.
- Smoke test không chỉ kiểm tra có sản phẩm mà còn kiểm tra local schema và kết quả mapping toàn cục.

Khi website đổi DOM, chỉ wrapper nguồn tương ứng cần sửa. Mapping toàn cục vẫn ổn định nếu ý nghĩa các trường cục bộ không đổi.
