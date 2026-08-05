# Product Data Integration - GAV/LAV/GLAV, MongoDB, Elasticsearch và PhoBERT

Project triển khai đề tài theo đúng chuỗi lý thuyết của học phần Tích hợp dữ liệu:

```text
Nguồn Web -> Wrapper/crawler -> Lược đồ cục bộ -> GAV/LAV/GLAV mapping
-> Schema matching & chuẩn hóa -> Blocking -> Entity resolution
-> Data fusion + provenance -> MongoDB/Elasticsearch
```

## 1. Điểm khác biệt của project

Project không crawl trực tiếp vào một cấu trúc chung. Bốn website tạo bốn lược đồ cục bộ:

- Viettel Store: `product_name`, `sale_price`, `list_price`, `technical_parameters`...
- FPT Shop: `product_title`, `current_price`, `old_price`, `spec_table`...
- Thế Giới Di Động: `name`, `price_online`, `price_market`, `parameter_list`...
- CellphoneS: `product_name`, `special_price`, `regular_price`, `technical_info`...

Các file `config/mappings/*.yaml` mô tả và thực thi ánh xạ sang lược đồ toàn cục gồm:

- `Product`
- `Variant`
- `Offer`
- `Specification`
- `SourceRecord`

Mỗi giá trị sau ánh xạ lưu đầy đủ lineage: nguồn, trường nguồn, giá trị thô, phép biến đổi, mapping ID, URL và thời điểm crawl.

## 2. Áp dụng lý thuyết

### GAV

Quan hệ toàn cục được vật chất hóa từ hợp các view nguồn đã chuyển đổi. Mapping engine thực thi phần này sau khi crawler tạo local record.

### LAV

Mỗi website được mô tả là một view không đầy đủ của lược đồ toàn cục theo giả định thế giới mở. Module `integration/query_rewriting` lựa chọn nguồn và viết lại truy vấn toàn cục thành kế hoạch nguồn.

### GLAV/TGD

Một bản ghi nguồn có thể sinh đồng thời `Product`, `Offer`, `Specification` và `SourceRecord`. Các TGD đơn giản được khai báo trong YAML và materialize bởi mapping engine.

### Schema matching

Tên thông số khác nhau như `Dung lượng`, `Bộ nhớ trong`, `ROM`, `SSD` được ánh xạ về `storage_gb`; đơn vị `1 TB` được đổi thành `1024 GB`. Trường không nhận dạng vẫn được giữ dưới namespace `other::...` để tránh mất dữ liệu.

### Entity resolution và data fusion

- Blocking: category, brand, model token, BM25, kNN embedding.
- Matching: luật, XGBoost, PhoBERT bi-encoder/cross-encoder.
- EGD/must-not-link: khác model hoặc khác dung lượng thì không ghép.
- Fusion: chọn giá trị chuẩn theo độ tin cậy nguồn, đồng thuận và độ mới; giá bán được giữ thành nhiều `Offer` thay vì ép thành một giá duy nhất.

## 3. Cài đặt

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
playwright install chromium
cp .env.example .env

docker compose up -d mongodb elasticsearch kibana
python scripts/init_mongo.py
python scripts/create_es_index.py
```

## 4. Chạy kiểm thử lý thuyết mapping

```bash
pytest -q
```

Ánh xạ dữ liệu mẫu:

```bash
python scripts/map_source_records.py \
  --input sample_data/source_records/source_records.jsonl \
  --output output/integrated_facts.jsonl
```

Viết lại truy vấn toàn cục bằng mô tả LAV:

```bash
python scripts/rewrite_global_query.py \
  --attributes Product.name,Product.brand,Offer.price \
  --filters '{"Product.brand":"Apple"}'
```

## 5. Kiểm tra crawl

```bash
python scripts/smoke_test_all.py
```

Chạy riêng từng nguồn:

```bash
scrapy crawl viettelstore -a categories=phone -a max_products=10 -O output/viettelstore.jsonl
scrapy crawl fptshop -a categories=phone -a max_products=10 -O output/fptshop.jsonl
scrapy crawl thegioididong -a categories=phone -a max_products=10 -O output/thegioididong.jsonl
scrapy crawl cellphones -a categories=phone -a max_products=10 -O output/cellphones.jsonl
```

Sau crawl, mỗi item có cả:

- trường generic hỗ trợ kiểm tra nhanh;
- `local`: bản ghi đúng lược đồ cục bộ;
- `integrated_fact`: kết quả GAV/GLAV đã có provenance.

## 6. Lưu trữ

MongoDB collections:

- `raw_products`: bản ghi crawler mới nhất;
- `integrated_facts`: dữ liệu sau mapping;
- `product_price_history`: lịch sử giá;
- `matching_pairs`: dữ liệu gán nhãn;
- `canonical_products`: bản ghi chuẩn;
- `crawl_errors`: lỗi wrapper/crawl.

Elasticsearch:

- raw/integrated index cho candidate generation;
- canonical index cho quick search và semantic search.

## 7. Tài liệu quan trọng

- `docs/ARCHITECTURE.md`: kiến trúc GAV/LAV/GLAV và provenance.
- `docs/SOURCE_MAPPING_CATALOG.md`: bảng ánh xạ thuộc tính bốn nguồn.
- `docs/CRAWL_AND_WRAPPER_THEORY.md`: wrapper theo lý thuyết tích hợp.
- `config/schemas/global_schema.yaml`: lược đồ toàn cục và ràng buộc.
- `config/mappings/*.yaml`: mapping máy đọc được.
- `CRAWL_VERIFICATION.md`: cách kiểm tra crawler và các điểm có thể thay đổi.

## 8. Nguyên tắc vận hành

- Tuân thủ `robots.txt`, tốc độ thấp và điều khoản của website.
- Không vượt CAPTCHA hoặc cơ chế giới hạn truy cập.
- Chạy smoke test trước crawl lớn vì DOM/API có thể thay đổi.
- Không xóa dữ liệu thô sau tích hợp; provenance là yêu cầu bắt buộc.

## Chạy kiểm thử đúng cách trên Windows

Từ bất kỳ thư mục nào, chạy script ở thư mục gốc project:

```cmd
run_tests.cmd
```

Hoặc PowerShell:

```powershell
.\run_tests.ps1
```

Nếu chạy thủ công, hãy đứng tại thư mục chứa `pyproject.toml`:

```powershell
cd D:\DT\IT5420-THDL\product-integration-theory
python -m pip install -r requirements.txt
python -m pip install -e .
python -m pytest -q
```

`python -m pytest` được khuyến nghị hơn gọi trực tiếp `pytest`, vì nó dùng đúng
Python interpreter/virtual environment đang hoạt động. File `tests/conftest.py`
cũng tự thêm project root vào `sys.path`, nên các package `integration` và
`product_crawler` vẫn được tìm thấy khi pytest được gọi từ thư mục cha.

## Lưu ý Scrapy 2.17+

Scrapy 2.17 không còn gọi `start_requests()`. Project hiện triển khai cả:

- `async def start()` cho Scrapy 2.13–2.17+;
- `def start_requests()` để tương thích Scrapy 2.12 trở xuống.

Smoke test sử dụng URL sản phẩm trực tiếp (`-a smoke_test=1`) và mặc định không khởi động Playwright.
Xem `FIX_SMOKE_TEST_SCRAPY_217.md`.

## Elasticsearch v2 và provenance

Từ bản sửa `raw-products-v2`, Elasticsearch chỉ lưu bản chiếu phục vụ tìm kiếm.
Dữ liệu `local`, `integrated_fact` và lineage đầy đủ được giữ tại MongoDB để
tránh xung đột kiểu dữ liệu của `raw_value` và đảm bảo truy vết nguồn gốc.

Tạo index:

```powershell
$env:ELASTICSEARCH_INDEX="raw-products-v2"
python scripts\create_es_index.py --index raw-products-v2
```

Xem thêm `FIX_ELASTIC_MAPPING_AND_SPECS.md`.
