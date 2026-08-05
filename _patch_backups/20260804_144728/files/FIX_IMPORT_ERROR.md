# Sửa lỗi ModuleNotFoundError khi chạy pytest

## Triệu chứng

```text
ModuleNotFoundError: No module named 'product_crawler'
ModuleNotFoundError: No module named 'integration'
```

## Nguyên nhân

`pytest` được gọi từ thư mục cha hoặc từ console script của một Python khác,
khiến thư mục gốc project không có trong `sys.path` lúc thu thập test.

## Thay đổi trong bản 2.1.0

- Thêm `pyproject.toml` để khai báo package và cấu hình pytest.
- Thêm `tests/conftest.py` để đưa project root vào `sys.path` trước khi import test.
- Thêm `run_tests.cmd` và `run_tests.ps1`; các script tự chuyển về đúng thư mục.
- Sửa `test_jsonld.py` để đường dẫn fixture không phụ thuộc current working directory.

## Chạy trên Windows

```powershell
cd D:\DT\IT5420-THDL\product-integration-theory
python -m pip install -r requirements.txt
python -m pip install -e .
python -m pytest -q
```

Hoặc chạy:

```cmd
run_tests.cmd
```

Nếu đang dùng virtual environment, hãy kích hoạt nó trước. Kiểm tra interpreter:

```powershell
python -c "import sys; print(sys.executable)"
python -c "import integration, product_crawler; print('IMPORT OK')"
```
