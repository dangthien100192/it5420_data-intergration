import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SPIDERS = ("viettelstore", "fptshop", "thegioididong", "cellphones")
OUTPUT = Path("output/smoke")


def run_spider(spider: str) -> tuple[bool, str]:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    path = OUTPUT / f"{spider}.jsonl"
    path.unlink(missing_ok=True)
    env = os.environ.copy()
    env.update({
        "ENABLE_MONGO": "0",
        "ENABLE_ELASTIC": "0",
        "SAVE_HTML_SNAPSHOTS": "0",
        "ENABLE_PLAYWRIGHT": "0",
        "VIETTEL_USE_PLAYWRIGHT": "0",
    })
    cmd = [
        sys.executable, "-m", "scrapy", "crawl", spider,
        "-a", "max_products=3",
        "-a", "smoke_test=1",
        "-s", "CLOSESPIDER_PAGECOUNT=100",
        "-s", "LOG_LEVEL=INFO",
        "-O", str(path),
    ]
    result = subprocess.run(cmd, env=env, text=True, capture_output=True)
    combined_log = "\n".join(x for x in (result.stdout, result.stderr) if x)
    if result.returncode != 0:
        return False, combined_log[-5000:]
    if not path.exists():
        return False, "Không tạo được file output"
    valid = []
    errors = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item.get("record_type") == "crawl_error":
            errors.append(item)
        elif all(item.get(k) for k in ("source", "source_product_id", "title", "url")):
            local = item.get("local") or {}
            integrated = item.get("integrated_fact") or {}
            entities = integrated.get("entities") or {}
            if not local:
                errors.append({"error_type": "missing_local_schema", "url": item.get("url")})
                continue
            if not entities.get("Product") or not entities.get("Offer"):
                errors.append({"error_type": "mapping_failed", "url": item.get("url"), "integrated_fact": integrated})
                continue
            if not integrated.get("lineage"):
                errors.append({"error_type": "missing_provenance", "url": item.get("url")})
                continue
            valid.append(item)
    if not valid:
        summary = json.dumps(errors[:3], ensure_ascii=False, indent=2)
        return False, f"Không có sản phẩm hợp lệ. Lỗi mẫu:\n{summary}\nLog:\n{combined_log[-5000:]}"
    return True, f"{len(valid)} sản phẩm hợp lệ; local={valid[0].get('local_schema_name')}; mapping={valid[0].get('integrated_fact', {}).get('mapping_strategy')}; title={valid[0]['title']}"


def main() -> int:
    if shutil.which("scrapy") is None:
        print("Chưa cài Scrapy. Chạy: pip install -r requirements.txt", file=sys.stderr)
        return 2
    failed = False
    for spider in SPIDERS:
        ok, message = run_spider(spider)
        print(f"[{'PASS' if ok else 'FAIL'}] {spider}: {message}")
        failed = failed or not ok
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
