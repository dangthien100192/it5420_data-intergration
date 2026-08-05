# Sửa lỗi Elasticsearch mapping và thông số bắt nhầm

## Nguyên nhân

`integrated_fact.lineage.raw_value` có thể là chuỗi, số, danh sách hoặc object.
Elasticsearch dynamic mapping đã suy luận field này là `text` từ document trước,
sau đó từ chối số nguyên với lỗi `cannot be changed from type [text] to [long]`.

## Thiết kế sửa

- MongoDB tiếp tục lưu đầy đủ source record, local schema, GLAV fact và provenance.
- Elasticsearch chỉ lưu search projection có kiểu ổn định.
- `specifications` dùng kiểu `flattened`.
- Elasticsearch không còn nhận trực tiếp `integrated_fact.lineage.raw_value`.
- Index mặc định đổi sang `raw-products-v2` để tránh mapping cũ của v1.
- Lỗi Elasticsearch mặc định không làm mất item/feed; bật
  `ELASTIC_FAIL_ON_ERROR=1` nếu cần fail-fast.
- Wrapper loại các hàng đánh giá/điều khoản khỏi thông số kỹ thuật.

## Tạo index mới

```powershell
$env:ELASTICSEARCH_INDEX="raw-products-v2"
python scripts\create_es_index.py --index raw-products-v2
```

Không cần xóa `raw-products-v1`. Sau khi kiểm tra dữ liệu v2, mới xóa v1 nếu cần.
