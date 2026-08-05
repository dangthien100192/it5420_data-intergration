# Product Integration Theory + ML/PhoBERT

Project tích hợp dữ liệu sản phẩm nhiều nguồn theo chuỗi:

```text
Website
  -> Scrapy wrapper/crawler
  -> raw_products + integrated_facts (GAV/LAV/GLAV, provenance)
  -> kiểm tra chất lượng pilot
  -> normalized_products
  -> blocking và candidate pairs
  -> gán nhãn MATCH/NON_MATCH
  -> XGBoost baseline + PhoBERT cross-encoder
  -> match_results + ràng buộc must-not-link
  -> clustering
  -> data fusion
  -> canonical_products
```

## Phạm vi thay đổi crawler

Các spider, selector và logic trích xuất đã smoke test trong `product-integration-theory-my` được giữ nguyên. Bản này chỉ bổ sung một lớp kiểm tra chất lượng ở `ValidateProductPipeline` để chặn trang danh mục/landing page trước khi ghi MongoDB, cùng bộ nhận diện dùng lại ở pipeline chuẩn hóa. Phần ML được bổ sung tại:

- `integration/records.py`: chuẩn hóa bản ghi phục vụ entity resolution;
- `integration/candidate_generation.py`: blocking và sinh cặp ứng viên;
- `integration/features.py`: đặc trưng chuỗi, model, RAM, storage, giá;
- `integration/modeling.py`: rule/XGBoost/PhoBERT ensemble;
- `integration/phobert/`: chuẩn bị dữ liệu, huấn luyện và suy luận PhoBERT;
- `integration/fusion.py`: clustering có must-not-link và hợp nhất dữ liệu;
- `scripts/*`: pipeline chạy từ MongoDB tới `canonical_products`.

## 1. Cài đặt

Crawler và pipeline rule:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -e .
Copy-Item .env.example .env
```

ML/PhoBERT nên dùng môi trường Python 3.11 hoặc 3.12 riêng nếu PyTorch chưa hỗ trợ phiên bản Python crawler hiện tại:

```powershell
python -m pip install -r requirements-ml.txt
python -m pip install -U scrapy-playwright playwright
python -m playwright install chromium
```

Khởi tạo dịch vụ và index:

```powershell
docker compose up -d mongodb elasticsearch kibana
python scripts\init_mongo.py
python scripts\create_es_index.py
```

## 2. Kiểm thử crawler

```powershell
python -m pytest -q
python scripts\smoke_test_all.py
```

Pilot crawl, ví dụ 30 sản phẩm mỗi nguồn:

```powershell
python -m scrapy crawl fptshop -a max_products=30 -s LOG_LEVEL=INFO -O output\fptshop-pilot.jsonl
python -m scrapy crawl cellphones -a max_products=30 -s LOG_LEVEL=INFO -O output\cellphones-pilot.jsonl
python -m scrapy crawl thegioididong -a max_products=30 -s LOG_LEVEL=INFO -O output\thegioididong-pilot.jsonl
python -m scrapy crawl viettelstore `
  -a max_products=10000 `
  -s VIETTEL_USE_PLAYWRIGHT=True `
  -s VIETTEL_MAX_LOAD_MORE=100 `
  -s LOG_LEVEL=INFO `
  -O output\viettelstore.jsonl
```

## 3. Kiểm tra dữ liệu pilot

Đọc trực tiếp `raw_products` trong MongoDB:

```powershell
python scripts\validate_pilot_data.py
```

Hoặc đọc các file JSONL:

```powershell
python scripts\validate_pilot_data.py `
  --input output\fptshop-pilot.jsonl `
  --input output\cellphones-pilot.jsonl `
  --input output\thegioididong-pilot.jsonl `
  --output output\pilot_quality_report.json
```

## 4. Chạy pipeline rule hoàn chỉnh

Pipeline này không cần mô hình đã huấn luyện:

```powershell
python scripts\run_integration_pipeline.py --replace
```

Các bước tương đương:

```powershell
python scripts\normalize_products.py --replace
python scripts\generate_matching_pairs.py --replace-unlabeled
python scripts\score_matching_pairs.py --threshold 0.85
python scripts\build_canonical_records.py --replace --threshold 0.85
python scripts\pipeline_status.py
```

## 5. Gán nhãn cặp sản phẩm

Xuất cặp chưa gán nhãn:

```powershell
python scripts\export_labeling_pairs.py `
  --status unlabeled `
  --limit 500 `
  --output data\labeling\matching_pairs_to_label.csv
```

Trong CSV, điền:

- `label=1`: cùng một biến thể sản phẩm;
- `label=0`: khác sản phẩm/khác biến thể;
- để trống hoặc `UNCERTAIN`: chưa chắc chắn.

Nhập nhãn:

```powershell
python scripts\import_pair_labels.py `
  --input data\labeling\matching_pairs_to_label.csv `
  --annotator thiendd8
```

## 6. Huấn luyện XGBoost baseline

Xuất toàn bộ cặp đã gán nhãn:

```powershell
python scripts\export_labeling_pairs.py `
  --status labeled `
  --output data\labeling\matching_pairs_labeled.csv
```

Huấn luyện:

```powershell
python -m integration.train_baseline `
  --input data\labeling\matching_pairs_labeled.csv `
  --output models\xgboost_product_matcher.joblib
```

Chấm lại cặp bằng rule + XGBoost:

```powershell
python scripts\score_matching_pairs.py `
  --baseline-model models\xgboost_product_matcher.joblib `
  --threshold 0.85
```

## 7. PhoBERT bi-encoder, NER và cross-encoder

Tạo embedding cho `normalized_products` để bổ sung candidate theo ngữ nghĩa:

```powershell
python scripts\encode_normalized_products.py --only-missing
python scripts\generate_matching_pairs.py --include-embedding-neighbors
```

Sau khi huấn luyện token classifier, có thể bổ sung BRAND/MODEL/RAM/STORAGE còn thiếu mà không ghi đè rule mặc định:

```powershell
python scripts\enrich_with_phobert_ner.py `
  --model models\phobert-token-classifier `
  --only-missing
```

Chuẩn bị dữ liệu cross-encoder:

```powershell
python scripts\prepare_phobert_pairs.py `
  --output data\training\phobert_pairs.csv
```

Huấn luyện:

```powershell
python -m integration.phobert.train_cross_encoder `
  --train-file data\training\phobert_pairs.csv `
  --output-dir models\phobert-cross-encoder
```

Chấm ensemble rule + XGBoost + PhoBERT:

```powershell
python scripts\score_matching_pairs.py `
  --baseline-model models\xgboost_product_matcher.joblib `
  --phobert-model models\phobert-cross-encoder `
  --threshold 0.85
```

## 8. Đánh giá và sinh bản ghi chuẩn

```powershell
python scripts\evaluate_matching.py
python scripts\build_canonical_records.py --replace --threshold 0.85
python scripts\pipeline_status.py
```

MongoDB collections:

| Collection | Chức năng |
|---|---|
| `raw_products` | Dữ liệu crawler mới nhất |
| `integrated_facts` | Kết quả ánh xạ GLAV và lineage |
| `normalized_products` | Bản ghi chuẩn hóa cho matching |
| `matching_pairs` | Cặp ứng viên, features và nhãn |
| `match_results` | Xác suất, dự đoán và must-not-link |
| `canonical_products` | Cụm sản phẩm đã fusion |
| `product_price_history` | Lịch sử giá |
| `crawl_errors` | Lỗi crawl |
| `rejected_products` | Bản sao các trang danh mục/record bị loại và lý do |

## 9. API

```powershell
uvicorn api.main:app --host 0.0.0.0 --port 8080
```

Các API chính:

- `GET /health`
- `GET /search?q=iphone`
- `GET /products/{source}/{source_product_id}`
- `GET /canonical/{canonical_product_id}`
- `GET /matches/{source}/{source_product_id}`
- `GET /pipeline/status`

## 10. Tài liệu

- `docs/PIPELINE_ML_PHOBERT.md`: giải thích từng bước ML;
- `docs/LABELING_GUIDE.md`: quy tắc gán nhãn;
- `docs/NON_PRODUCT_CLEANUP_AND_HARD_NEGATIVES.md`: dọn trang danh mục và giữ hard negative;
- `docs/ARCHITECTURE.md`: GAV/LAV/GLAV và provenance;
- `docs/CRAWLER_BASE_README.md`: tài liệu project crawler nền;
- `integration/phobert/README.md`: dữ liệu và lệnh PhoBERT.

## Dọn trang danh mục và hard negative

Trước khi huấn luyện, dọn các landing page bị lưu nhầm và chạy lại pipeline:

```powershell
python scripts\remove_non_product_records.py --source fptshop
python scripts\remove_non_product_records.py --source fptshop --apply
python scripts\run_integration_pipeline.py --replace
```

Hoặc dùng một lệnh:

```powershell
python scripts\run_integration_pipeline.py --replace --clean-non-products
```

Xem hướng dẫn chi tiết tại `docs/NON_PRODUCT_CLEANUP_AND_HARD_NEGATIVES.md`.
