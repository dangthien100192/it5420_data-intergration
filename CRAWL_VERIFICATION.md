# Báo cáo kiểm tra phương án crawl

Ngày kiểm tra thiết kế: **27/07/2026**.

## FPT Shop

- Trang danh mục điện thoại trả về nội dung sản phẩm ở HTML có thể đọc được.
- `robots.txt` khai báo `Sitemap: https://fptshop.com.vn/sitemap.xml` và không cấm trang chi tiết sản phẩm.
- Spider dùng sitemap làm nguồn chính; trang danh mục là fallback.
- URL sản phẩm thường có dạng `/dien-thoai/<slug>`.

## CellphoneS

- `robots.txt` khai báo sitemap index `https://cellphones.com.vn/sitemap/sitemap_index.xml?v=google`.
- Robots cấm phần lớn URL query; spider không crawl bộ lọc query và chỉ dùng sitemap/trang SEO công khai.
- Trang sản phẩm cung cấp tên, giá và bảng thông số; spider ưu tiên Product JSON-LD rồi dùng selector bảng thông số.
- URL sản phẩm thường kết thúc bằng `.html`; các khu vực `sforum`, checkout, customer, search và technical paths bị loại trừ.

## Thế Giới Di Động

- `robots.txt` công khai sitemap sản phẩm tại `/newsitemap/sitemap-product`.
- Trang danh mục `/dtdd` và trang chi tiết `/dtdd/<slug>` có nội dung sản phẩm.
- Spider theo sitemap sản phẩm và chỉ nhận các prefix ngành hàng được cấu hình.
- Tốc độ mặc định thấp vì website có thể phản hồi chậm.

## Viettel Store

- Trang danh mục công khai: `/dien-thoai`, `/laptop`, `/may-tinh-bang`.
- Trang chi tiết quan sát được có dạng `/<category>/<slug>-pid<id>.html`.
- Không xác nhận được sitemap sản phẩm ổn định, vì vậy spider khám phá liên kết từ danh mục.
- Khi danh sách dùng JavaScript hoặc nút “Xem thêm sản phẩm”, spider dùng Playwright để cuộn và bấm nút theo giới hạn cấu hình.

## Mức độ kiểm chứng

- Cấu trúc URL, robots, sitemap và nội dung trang đã được kiểm tra qua truy cập web công khai.
- Parser được thiết kế theo JSON-LD chuẩn và có fixture/unit test.
- Môi trường tạo gói mã nguồn không có DNS ra Internet nên không thể chạy end-to-end trực tiếp từ container tạo file. Vì vậy `scripts/smoke_test_all.py` được cung cấp để kiểm chứng trực tiếp từ máy triển khai có Internet.
- Không thể bảo đảm selector tồn tại vĩnh viễn. Smoke test phải được chạy trước mỗi đợt crawl lớn.

## Bổ sung kiểm chứng FPT landing v2 (04/08/2026)

Các URL FPT có cùng độ sâu với trang sản phẩm nhưng thực tế là landing/category đã được bổ sung vào fixture kiểm thử: `kem-ban-phim`, `apple-ipad`, `gigabyte`, `masstel`, `redmagic`. Detector kết hợp absence of Product JSON-LD/offer, ảnh placeholder, marketing copy và bảng giá nhiều model; không dựa riêng vào URL.
