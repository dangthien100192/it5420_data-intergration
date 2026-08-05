# Báo cáo bản ghép project

## Nguồn nền

- Nền crawler: `product-integration-theory-my.zip`.
- Tham khảo ML/PhoBERT: `product-integration-phobert(1).zip`.

## Nguyên tắc ghép

- Không thay đổi 16 file Python trong `product_crawler/`.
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
- 13 unit test không phụ thuộc dịch vụ ngoài đã đạt.
- Luồng offline normalize → candidate → score → cluster → canonical đã đạt.
- SHA-256 của toàn bộ file Python trong `product_crawler/` giống project nền.

Full test crawler cần chạy trong virtual environment đã cài `requirements.txt`:

```powershell
python -m pytest -q
```
