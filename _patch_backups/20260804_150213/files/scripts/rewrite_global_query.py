from __future__ import annotations

import argparse
import json

from integration.mapping import MappingRegistry
from integration.query_rewriting import GlobalQuery, LAVQueryRewriter


def main() -> None:
    parser = argparse.ArgumentParser(description="Rewrite a global query to LAV source plans")
    parser.add_argument("--entity", default="Product")
    parser.add_argument("--attributes", default="Product.name,Product.brand,Offer.price")
    parser.add_argument("--filters", default='{"Product.brand":"Apple"}')
    parser.add_argument("--mapping-dir", default="config/mappings")
    args = parser.parse_args()
    query = GlobalQuery(
        entity=args.entity,
        attributes=[item.strip() for item in args.attributes.split(",") if item.strip()],
        filters=json.loads(args.filters),
    )
    plans = LAVQueryRewriter(MappingRegistry(args.mapping_dir)).rewrite(query)
    print(json.dumps(plans, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
