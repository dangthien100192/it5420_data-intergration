# Hướng dẫn gán nhãn matching pairs

## MATCH = 1

Hai bản ghi mô tả cùng một biến thể có thể bán độc lập:

- cùng brand;
- cùng model;
- cùng dung lượng lưu trữ khi có;
- cùng RAM khi RAM là thuộc tính biến thể;
- khác màu vẫn có thể MATCH nếu mục tiêu canonical ở cấp model/RAM/storage, màu được giữ trong `colors`.

## NON_MATCH = 0

- khác brand;
- khác model: `S24` và `S24 Ultra`;
- khác storage: `128GB` và `256GB`;
- khác RAM: `8GB` và `12GB` khi là hai SKU;
- sản phẩm và phụ kiện;
- điện thoại mới và máy cũ/đã kích hoạt nếu đề tài phân biệt tình trạng.

## UNCERTAIN

Để trống nhãn khi trang nguồn không đủ dữ liệu. Không ép nhãn đoán.

## Chất lượng tập dữ liệu

- cân bằng positive/negative tương đối;
- ưu tiên hard negative;
- có đủ bốn nguồn;
- không để cùng group/model nằm ở cả train và test;
- rà soát chéo tối thiểu một phần dữ liệu bởi người thứ hai.


## Hard negative

`HARD_NEGATIVE` là cặp nhìn rất giống nhau nhưng chắc chắn không phải cùng biến thể, ví dụ:

- iPhone 16 và iPhone 16 Pro Max;
- iPhone 16 128GB và iPhone 16 256GB;
- cùng dòng máy nhưng khác RAM/dung lượng rõ ràng.

Các cặp này vẫn gán `label = 0`. Khi import, pipeline tự đặt `training_role = HARD_NEGATIVE` nếu cặp có độ tương đồng cao và có mâu thuẫn model/RAM/storage. Không dùng trang danh mục hoặc dữ liệu crawl lỗi làm hard negative vì mô hình sẽ học lỗi dữ liệu thay vì học ranh giới sản phẩm.
