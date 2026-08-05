# Loại trang danh mục và giữ hard negative

## Mục tiêu

- Loại các trang danh mục/landing page bị lưu nhầm vào `raw_products`.
- Không để các bản ghi này đi vào `normalized_products`, `matching_pairs` và `canonical_products`.
- Giữ các cặp rất giống nhau nhưng khác model/dung lượng làm `HARD_NEGATIVE` để huấn luyện.

## Các lớp bảo vệ

1. `ValidateProductPipeline` chặn trang danh mục trước khi ghi MongoDB ở các lần crawl sau.
2. `normalize_products.py` tiếp tục từ chối bản ghi không phải trang sản phẩm nếu dữ liệu cũ vẫn còn.
3. `validate_pilot_data.py` báo lỗi `non_product_page` để kiểm tra chất lượng.
4. `remove_non_product_records.py` dọn dữ liệu cũ và lưu bản sao vào `rejected_products`.

## Kiểm tra trước khi xóa

```powershell
python scripts\remove_non_product_records.py --source fptshop
```

Lệnh trên chỉ báo cáo, chưa xóa.

## Dọn dữ liệu

```powershell
python scripts\remove_non_product_records.py --source fptshop --apply
```

Script sẽ:

- lưu bản sao và lý do loại vào `rejected_products`;
- xóa khỏi `raw_products`, `integrated_facts`, `normalized_products`;
- xóa các `matching_pairs`, `match_results`, `canonical_products` liên quan.

## Chạy lại pipeline sạch

```powershell
python scripts\run_integration_pipeline.py --replace --clean-non-products
```

Tương đương:

```powershell
python scripts\remove_non_product_records.py --apply
python scripts\validate_pilot_data.py
python scripts\normalize_products.py --replace
python scripts\generate_matching_pairs.py --replace-unlabeled
python scripts\score_matching_pairs.py --replace --threshold 0.85
python scripts\build_canonical_records.py --replace --threshold 0.85
python scripts\pipeline_status.py
```

## Giữ hard negative

File mẫu đã rà soát:

```text
data/labeling/pilot_hard_negatives_reviewed.csv
```

Nhập sau khi đã sinh lại candidate:

```powershell
python scripts\import_pair_labels.py `
  --input data\labeling\pilot_hard_negatives_reviewed.csv `
  --annotator thiendd8
```

Các cặp `label=0` có độ tương đồng cao nhưng mâu thuẫn model/dung lượng sẽ được đánh dấu:

```text
training_role = HARD_NEGATIVE
```

Các cặp âm thông thường được đánh dấu `NEGATIVE`; cặp dương là `POSITIVE`.
