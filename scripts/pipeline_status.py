from __future__ import annotations

import json

from _runtime import mongo_connection


def main() -> None:
    client, db = mongo_connection()
    status = {
        "raw_products": db.raw_products.count_documents({}),
        "integrated_facts": db.integrated_facts.count_documents({}),
        "normalized_products": db.normalized_products.count_documents({}),
        "matching_pairs": db.matching_pairs.count_documents({}),
        "labeled_pairs": db.matching_pairs.count_documents({"label": {"$in": [0, 1]}}),
        "hard_negative_pairs": db.matching_pairs.count_documents({"training_role": "HARD_NEGATIVE"}),
        "unlabeled_pairs": db.matching_pairs.count_documents({"label": None}),
        "match_results": db.match_results.count_documents({}),
        "predicted_matches": db.match_results.count_documents({"predicted_label": 1}),
        "must_not_links": db.match_results.count_documents({"must_not_link": True}),
        "canonical_products": db.canonical_products.count_documents({}),
        "rejected_products": db.rejected_products.count_documents({}),
    }
    by_source = list(db.raw_products.aggregate([{"$group": {"_id": "$source", "count": {"$sum": 1}}}, {"$sort": {"_id": 1}}]))
    status["raw_by_source"] = {row["_id"]: row["count"] for row in by_source}
    client.close()
    print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
