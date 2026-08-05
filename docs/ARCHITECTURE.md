# Kiến trúc tích hợp dữ liệu chuyên sâu

## 1. Các tầng dữ liệu

1. **Source page**: HTML/JSON-LD/API do website cung cấp.
2. **Local source record**: wrapper của từng website tạo một lược đồ cục bộ riêng, ví dụ `sale_price` của Viettel Store và `special_price` của CellphoneS.
3. **Integrated fact**: mapping engine thực thi quy tắc GAV/GLAV để tạo các quan hệ toàn cục `Product`, `Variant`, `Offer`, `Specification`, `SourceRecord`.
4. **Candidate pair**: blocking bằng category, brand, model token, BM25 và PhoBERT embedding.
5. **Match decision**: rule + XGBoost + PhoBERT cross-encoder; EGD/must-not-link ngăn ghép khác dung lượng/model.
6. **Canonical record**: fusion theo từng thuộc tính, giữ evidence và offer của mọi nguồn.
7. **Search view**: Elasticsearch materialized view cho quick search và semantic search.

## 2. Áp dụng GAV

Mỗi quan hệ toàn cục được xem là hợp của các view nguồn đã biến đổi:

```text
GlobalProduct = VTS_to_Product ∪ FPT_to_Product ∪ TGDD_to_Product ∪ CPS_to_Product
GlobalOffer   = VTS_to_Offer   ∪ FPT_to_Offer   ∪ TGDD_to_Offer   ∪ CPS_to_Offer
```

Các quy tắc thực thi nằm trong `config/mappings/*.yaml`. Đây là cách vật chất hóa thuận tiện khi lược đồ toàn cục đã ổn định.

## 3. Áp dụng LAV

Mỗi nguồn được mô tả là một view không đầy đủ của lược đồ toàn cục, theo giả định thế giới mở:

```text
VTS_ProductPage(...) ⊆ Product ⋈ Variant ⋈ Offer ⋈ Specification
```

`LAVQueryRewriter` sử dụng mô tả này để lựa chọn nguồn có khả năng trả lời một truy vấn toàn cục. Nguồn mới có thể thêm bằng một file YAML mà không sửa lược đồ chung.

## 4. Áp dụng GLAV và TGD

Một mapping có thể nối/trích xuất nhiều trường nguồn rồi tạo nhiều thực thể đích. Ví dụ:

```text
FPT_ProductDetail(id,name,price,specs,url)
 -> exists p,o,s Product(p,name) ∧ Offer(o,p,price) ∧ SourceRecord(s,id,url)
```

Các TGD đơn giản được materialize trong mapping engine. Các EGD/must-not-link được dùng ở bước entity resolution.

## 5. Provenance

Mỗi giá trị toàn cục có:

- nguồn và mã sản phẩm nguồn;
- trường cục bộ;
- giá trị thô;
- phép biến đổi;
- mã mapping;
- URL và thời điểm crawl;
- độ tin cậy.

Do đó hệ thống không chỉ biết `Offer.price=13.990.000`, mà còn biết nó đến từ `local.sale_price`, qua phép `integer_price`, theo quy tắc `vts-p5`.

## 6. Vì sao không crawl thẳng vào lược đồ chung?

Crawl thẳng làm mất dị biệt nguồn, khó kiểm thử mapping và không thể chứng minh provenance. Project này giữ nguyên local schema trước khi chuyển đổi, phù hợp lý thuyết wrapper - matching - mapping - fusion.
