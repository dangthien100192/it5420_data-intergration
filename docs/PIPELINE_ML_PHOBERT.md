# Pipeline ML và PhoBERT sau pilot crawl

## 1. Chuẩn hóa

`normalize_products.py` tạo `normalized_products` từ `raw_products`:

- chuẩn hóa tên và thương hiệu;
- chuẩn hóa category về `PHONE`, `LAPTOP`, `TABLET`, `WATCH`;
- ánh xạ thông số về `ram_gb`, `storage_gb`, `screen_size_inch`...;
- suy ra model từ tên sản phẩm;
- tạo `search_text` dùng cho ML/PhoBERT.

Dữ liệu thô không bị ghi đè.

## 2. Blocking và candidate generation

Không so sánh tích Descartes toàn bộ dữ liệu. Các block hiện dùng:

- `brand + category`;
- `brand + model prefix`;
- `category + model prefix`;
- brand fallback.

Chỉ tạo cặp khác nguồn. Mỗi cặp có `blocking_reasons`, `preliminary_score` và feature vector.

## 3. Đặc trưng baseline

- RapidFuzz ratio/token-set;
- Jaccard token;
- model similarity;
- exact match brand/category/RAM/storage;
- độ tương đồng giá;
- numeric token overlap;
- cờ mâu thuẫn model/RAM/storage/category/brand.

Ràng buộc must-not-link có quyền ưu tiên cao hơn model dự đoán.

## 4. Dữ liệu gán nhãn

Nhãn ở cấp **biến thể sản phẩm**, không chỉ cấp dòng sản phẩm. Ví dụ:

- `iPhone 16 128GB` và `iPhone 16 128 GB`: MATCH;
- `iPhone 16 128GB` và `iPhone 16 256GB`: NON_MATCH;
- `Galaxy S24` và `Galaxy S24 Ultra`: NON_MATCH.

Chia train/test theo group/model để tránh cùng một sản phẩm xuất hiện ở cả hai tập và làm kết quả đánh giá quá lạc quan.

## 5. XGBoost

XGBoost học trên feature vector có cấu trúc. Ưu điểm:

- huấn luyện nhanh;
- giải thích được feature importance;
- hoạt động tốt khi dữ liệu gán nhãn còn ít;
- dùng làm baseline so sánh với PhoBERT.

## 6. PhoBERT cross-encoder

Cross-encoder nhận cùng lúc hai mô tả:

```text
[Tên | brand | model | RAM | storage] A
[Tên | brand | model | RAM | storage] B
```

Mô hình học được biến thể cách viết tiếng Việt tốt hơn rule, nhưng cần hard negatives và dữ liệu đủ lớn.

## 7. Ensemble

Mặc định:

- rule: 0.25;
- XGBoost: 0.35;
- PhoBERT: 0.40.

Nếu chưa có model, trọng số được chuẩn hóa trên các thành phần đang có.

## 8. Clustering và fusion

Cạnh có xác suất trên threshold được nối bằng constrained union-find. Không merge khi:

- có must-not-link trực tiếp hoặc xuyên cụm;
- cụm mới chứa hai bản ghi từ cùng một nguồn.

Sau clustering:

- title/brand/category/model được chọn theo trust + agreement + recency;
- specifications được majority fusion;
- giá không bị ép thành một giá duy nhất mà được giữ dưới danh sách `offers`;
- provenance và match evidence được lưu đầy đủ.
