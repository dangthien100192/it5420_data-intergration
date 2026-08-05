from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable

import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

from integration.records import format_product_text


def mean_pool(last_hidden_state, attention_mask):
    mask = attention_mask.unsqueeze(-1).expand(last_hidden_state.size()).float()
    summed = torch.sum(last_hidden_state * mask, dim=1)
    counts = torch.clamp(mask.sum(dim=1), min=1e-9)
    return summed / counts


class PhoBERTEncoder:
    def __init__(self, model_name: str = "vinai/phobert-base-v2", max_length: int = 256):
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModel.from_pretrained(model_name).eval()
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device)
        self.max_length = max_length
        self.model_name = model_name

    def encode(self, records: list[dict], batch_size: int = 16) -> list[list[float]]:
        result: list[list[float]] = []
        for offset in range(0, len(records), batch_size):
            batch_records = records[offset : offset + batch_size]
            texts = [format_product_text(record) for record in batch_records]
            encoded = self.tokenizer(
                texts,
                padding=True,
                truncation=True,
                max_length=self.max_length,
                return_tensors="pt",
            ).to(self.device)
            with torch.inference_mode():
                output = self.model(**encoded)
                embeddings = mean_pool(output.last_hidden_state, encoded["attention_mask"])
                embeddings = F.normalize(embeddings, p=2, dim=1).cpu().tolist()
            result.extend(embeddings)
        return result


def read_jsonl(path: str | Path) -> list[dict]:
    with Path(path).open(encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Normalized product JSONL")
    parser.add_argument("--output", required=True)
    parser.add_argument("--model", default="vinai/phobert-base-v2")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-length", type=int, default=256)
    args = parser.parse_args()

    products = read_jsonl(args.input)
    encoder = PhoBERTEncoder(args.model, max_length=args.max_length)
    embeddings = encoder.encode(products, batch_size=args.batch_size)
    with Path(args.output).open("w", encoding="utf-8") as target:
        for product, embedding in zip(products, embeddings):
            product["embedding"] = embedding
            product["embedding_model"] = args.model
            target.write(json.dumps(product, ensure_ascii=False) + "\n")
    print(f"Encoded {len(products)} products to {args.output}")


if __name__ == "__main__":
    main()
