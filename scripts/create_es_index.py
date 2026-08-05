import argparse
import os

from dotenv import load_dotenv
from elasticsearch import Elasticsearch

from product_crawler.elasticsearch_schema import DEFAULT_INDEX, index_definition


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--index",
        default=os.getenv("ELASTICSEARCH_INDEX", DEFAULT_INDEX),
    )
    parser.add_argument(
        "--recreate",
        action="store_true",
        help="Xóa index cùng tên trước khi tạo lại. Chỉ dùng khi đã sao lưu dữ liệu cần thiết.",
    )
    args = parser.parse_args()

    url = os.getenv("ELASTICSEARCH_URL", "http://localhost:9200")
    client = Elasticsearch(url)

    exists = client.indices.exists(index=args.index)
    if exists and args.recreate:
        client.indices.delete(index=args.index)
        exists = False
        print(f"Deleted index: {args.index}")

    if exists:
        print(f"Index already exists: {args.index}")
        return

    client.indices.create(index=args.index, **index_definition())
    print(f"Created index: {args.index}")


if __name__ == "__main__":
    main()
