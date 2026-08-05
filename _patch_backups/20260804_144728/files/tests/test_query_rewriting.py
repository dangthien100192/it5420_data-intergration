from pathlib import Path

from integration.mapping import MappingRegistry
from integration.query_rewriting import GlobalQuery, LAVQueryRewriter

ROOT = Path(__file__).resolve().parents[1]


def test_lav_source_selection_and_rewriting():
    rewriter = LAVQueryRewriter(MappingRegistry(ROOT / "config/mappings"))
    plans = rewriter.rewrite(GlobalQuery(
        entity="Product",
        attributes=["Product.name", "Product.brand", "Offer.price"],
        filters={"Product.brand": "Apple"},
    ))
    assert {plan["source"] for plan in plans} == {"viettelstore", "fptshop", "thegioididong", "cellphones"}
    assert all(plan["filters"] for plan in plans)
