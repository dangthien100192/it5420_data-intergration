from __future__ import annotations

import argparse
import json
from pathlib import Path

from integration.mapping import MappingRegistry, SourceToGlobalMapper


def main() -> None:
    parser = argparse.ArgumentParser(description="Materialize GAV/GLAV mappings from raw source records")
    parser.add_argument("--input", required=True, help="JSONL raw records")
    parser.add_argument("--output", required=True, help="JSONL integrated facts")
    parser.add_argument("--mapping-dir", default="config/mappings")
    args = parser.parse_args()

    mapper = SourceToGlobalMapper(MappingRegistry(args.mapping_dir))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with Path(args.input).open(encoding="utf-8") as src, output.open("w", encoding="utf-8") as dst:
        for line in src:
            if not line.strip():
                continue
            record = json.loads(line)
            fact = mapper.map_record(record)
            dst.write(json.dumps(fact, ensure_ascii=False) + "\n")
            count += 1
    print(f"Mapped {count} records -> {output}")


if __name__ == "__main__":
    main()
