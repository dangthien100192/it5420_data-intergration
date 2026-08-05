import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from elasticsearch import Elasticsearch
from fastapi import FastAPI, HTTPException, Query
from pymongo import MongoClient

load_dotenv()

mongo_client = None
es_client = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global mongo_client, es_client
    mongo_client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"), serverSelectionTimeoutMS=3000)
    es_client = Elasticsearch(os.getenv("ELASTICSEARCH_URL", "http://localhost:9200"), request_timeout=10)
    yield
    mongo_client.close()
    es_client.close()


app = FastAPI(title="Product Integration API", version="1.0", lifespan=lifespan)


@app.get("/health")
def health():
    result = {"api": "ok", "mongo": False, "elasticsearch": False}
    try:
        mongo_client.admin.command("ping")
        result["mongo"] = True
    except Exception:
        pass
    try:
        result["elasticsearch"] = bool(es_client.ping())
    except Exception:
        pass
    return result


@app.get("/search")
def search(
    q: str = Query(min_length=2, max_length=200),
    source: str | None = None,
    brand: str | None = None,
    min_price: int | None = None,
    max_price: int | None = None,
    size: int = Query(default=20, ge=1, le=100),
):
    filters = []
    if source:
        filters.append({"term": {"source": source}})
    if brand:
        filters.append({"term": {"brand": brand}})
    if min_price is not None or max_price is not None:
        price_range = {}
        if min_price is not None:
            price_range["gte"] = min_price
        if max_price is not None:
            price_range["lte"] = max_price
        filters.append({"range": {"price": price_range}})

    response = es_client.search(
        index=os.getenv("ELASTICSEARCH_INDEX", "raw-products-v1"),
        size=size,
        query={
            "bool": {
                "must": [{
                    "multi_match": {
                        "query": q,
                        "fields": ["title^5", "brand^2", "category", "description", "specifications.*"],
                        "fuzziness": "AUTO",
                    }
                }],
                "filter": filters,
            }
        },
    )
    return {
        "total": response["hits"]["total"]["value"],
        "items": [{"score": hit["_score"], **hit["_source"]} for hit in response["hits"]["hits"]],
    }


@app.get("/products/{source}/{source_product_id}")
def get_product(source: str, source_product_id: str):
    db = mongo_client[os.getenv("MONGO_DB", "product_integration")]
    product = db.raw_products.find_one(
        {"source": source, "source_product_id": source_product_id},
        {"_id": 0},
    )
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@app.get("/canonical/{canonical_product_id}")
def get_canonical_product(canonical_product_id: str):
    db = mongo_client[os.getenv("MONGO_DB", "product_integration")]
    product = db.canonical_products.find_one(
        {"_id": canonical_product_id},
        {"_id": 0},
    )
    if not product:
        raise HTTPException(status_code=404, detail="Canonical product not found")
    return product


@app.get("/matches/{source}/{source_product_id}")
def get_product_matches(source: str, source_product_id: str):
    db = mongo_client[os.getenv("MONGO_DB", "product_integration")]
    ref = f"{source}::{source_product_id}"
    rows = list(
        db.match_results.find(
            {"$or": [{"left_ref": ref}, {"right_ref": ref}]},
            {"_id": 0},
        ).sort("probability", -1).limit(100)
    )
    return {"record_ref": ref, "count": len(rows), "items": rows}


@app.get("/pipeline/status")
def pipeline_status():
    db = mongo_client[os.getenv("MONGO_DB", "product_integration")]
    return {
        "raw_products": db.raw_products.count_documents({}),
        "normalized_products": db.normalized_products.count_documents({}),
        "matching_pairs": db.matching_pairs.count_documents({}),
        "labeled_pairs": db.matching_pairs.count_documents({"label": {"$in": [0, 1]}}),
        "match_results": db.match_results.count_documents({}),
        "canonical_products": db.canonical_products.count_documents({}),
    }
