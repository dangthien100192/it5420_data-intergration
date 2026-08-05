# Báo cáo bản ghép project

## Nguồn nền

- Nền crawler: `product-integration-theory-my.zip`.
- Tham khảo ML/PhoBERT: `product-integration-phobert(1).zip`.

## Nguyên tắc ghép

- Giữ nguyên các spider, selector và logic trích xuất đã smoke test; bổ sung kiểm tra chặn trang danh mục tại pipeline validation.
- Không đưa `.env`, mật khẩu, cache, virtual environment hoặc dữ liệu output cũ vào gói.
- GAV/LAV/GLAV, mapping YAML và provenance của project nền được giữ lại.
- ML/PhoBERT được bổ sung ở tầng sau crawl.

## Thành phần bổ sung

1. Chuẩn hóa `raw_products` thành `normalized_products`.
2. Blocking và candidate generation khác nguồn.
3. Feature engineering và must-not-link.
4. Xuất/nhập dữ liệu gán nhãn.
5. XGBoost baseline.
6. PhoBERT bi-encoder embedding.
7. PhoBERT token classifier.
8. PhoBERT cross-encoder matching.
9. Rule/XGBoost/PhoBERT ensemble.
10. Constrained clustering và data fusion.
11. Đánh giá Precision/Recall/F1.
12. API và pipeline status.

## Kiểm tra đã thực hiện

- `compileall` thành công cho `integration`, `scripts`, `api`, `tests`.
- 20 unit test không phụ thuộc Scrapy/MongoDB đã đạt; các test crawler đầy đủ cần chạy trong virtual environment của project.
- Luồng offline mới xác nhận 3 trang danh mục FPT bị loại và 3 cặp khác model/dung lượng được đánh dấu must-not-link/hard negative.
- Các file spider giữ nguyên; `product_crawler/pipelines.py` và `product_crawler/utils/product_page.py` được cập nhật để ngăn dữ liệu danh mục đi vào hệ thống.

Full test crawler cần chạy trong virtual environment đã cài `requirements.txt`:

```powershell
python -m pytest -q
```
