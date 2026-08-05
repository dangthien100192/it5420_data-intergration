# Pipeline PhoBERT

PhoBERT trong project có hai vai trò độc lập:

1. **Cross-encoder**: nhận hai mô tả sản phẩm và dự đoán `MATCH/NON_MATCH`.
2. **Token classification**: nhận tên sản phẩm và trích xuất `BRAND`, `MODEL`, `RAM`, `STORAGE`, `COLOR`.

Crawler không phụ thuộc PhoBERT. Dữ liệu crawl được giữ nguyên trong MongoDB; mô hình chỉ chạy ở tầng entity resolution.

## Cross-encoder

```powershell
python -m integration.phobert.prepare_dataset `
  --input data\labeling\matching_pairs_labeled.csv `
  --output data\training\phobert_pairs.csv

python -m integration.phobert.train_cross_encoder `
  --train-file data\training\phobert_pairs.csv `
  --output-dir models\phobert-cross-encoder
```

Nên có tối thiểu vài trăm cặp, đủ cả positive/negative và nhiều hard negative như:

- cùng model nhưng khác `128GB/256GB`;
- `Pro/Pro Max`;
- cùng tên dòng nhưng khác RAM;
- điện thoại và phụ kiện có tên gần nhau.

## Token classifier

Dữ liệu đầu vào JSONL:

```json
{"tokens":["OPPO","Reno16","F","5G","8GB","256GB"],"ner_tags":["B-BRAND","B-MODEL","I-MODEL","I-MODEL","B-RAM","B-STORAGE"]}
```

```powershell
python -m integration.phobert.train_token_classifier `
  --train-file data\training\product_ner.jsonl `
  --output-dir models\phobert-token-classifier
```

PhoBERT cần văn bản tiếng Việt đã tách từ tốt. Với dữ liệu thật nên chuẩn bị nhãn bằng công cụ annotation và rà soát thủ công.
