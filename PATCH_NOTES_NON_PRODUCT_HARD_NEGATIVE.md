# Patch: loại trang danh mục và hard negative

## Thay đổi chính

- Thêm bộ nhận diện bảo thủ cho trang danh mục/landing page.
- Chặn bản ghi không phải sản phẩm tại `ValidateProductPipeline` trước khi ghi MongoDB.
- `normalize_product_document()` từ chối dữ liệu danh mục còn sót.
- `validate_pilot_data.py` báo `non_product_page`.
- Thêm `remove_non_product_records.py` với dry-run mặc định và lưu bản sao vào `rejected_products` khi dùng `--apply`.
- Thêm đặc trưng xung đột model:
  - `model_variant_conflict`: ví dụ bản thường và `Pro Max`.
  - `model_number_conflict`: ví dụ iPhone 15 và iPhone 16.
- Khác model/dung lượng được đưa vào `must_not_link` và có thể đánh dấu `HARD_NEGATIVE`.
- Khi sinh lại candidate, giữ nguyên `label`, `training_role`, `annotator`, `notes`, `labeled_at`.
- Thêm file `data/labeling/pilot_hard_negatives_reviewed.csv` gồm ba cặp âm khó hợp lệ.

## Lệnh chạy

```powershell
python scripts\remove_non_product_records.py --source fptshop
python scripts\remove_non_product_records.py --source fptshop --apply
python scripts\run_integration_pipeline.py --replace
python scripts\import_pair_labels.py `
  --input data\labeling\pilot_hard_negatives_reviewed.csv `
  --annotator thiendd8
python scripts\score_matching_pairs.py --replace --threshold 0.85
python scripts\build_canonical_records.py --replace --threshold 0.85
python scripts\pipeline_status.py
```
