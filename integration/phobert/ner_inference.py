from __future__ import annotations

from collections import defaultdict
from typing import Any

import torch
from transformers import AutoModelForTokenClassification, AutoTokenizer

from integration.normalize import extract_capacities_gb, normalize_brand


class PhoBERTEntityExtractor:
    def __init__(self, model_path: str, max_length: int = 256):
        self.tokenizer = AutoTokenizer.from_pretrained(model_path, use_fast=False)
        self.model = AutoModelForTokenClassification.from_pretrained(model_path).eval()
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device)
        self.max_length = max_length
        self.model_path = model_path

    @staticmethod
    def _clean_piece(piece: str) -> str:
        return piece.replace("@@", "").replace("▁", "").strip()

    def extract(self, text: str) -> dict[str, list[str]]:
        encoded = self.tokenizer(text, return_tensors="pt", truncation=True, max_length=self.max_length).to(self.device)
        with torch.inference_mode():
            labels = self.model(**encoded).logits.argmax(dim=-1)[0].cpu().tolist()
        tokens = self.tokenizer.convert_ids_to_tokens(encoded["input_ids"][0].cpu().tolist())
        entities: dict[str, list[str]] = defaultdict(list)
        current_type = None
        current_tokens: list[str] = []

        def flush() -> None:
            nonlocal current_type, current_tokens
            if current_type and current_tokens:
                value = " ".join(token for token in current_tokens if token).strip()
                if value:
                    entities[current_type].append(value)
            current_type = None
            current_tokens = []

        for token, label_id in zip(tokens, labels):
            label = self.model.config.id2label.get(label_id, "O")
            if label == "O" or token in self.tokenizer.all_special_tokens:
                flush()
                continue
            prefix, entity_type = label.split("-", 1)
            piece = self._clean_piece(token)
            if prefix == "B" or entity_type != current_type:
                flush()
                current_type = entity_type
                current_tokens = [piece]
            else:
                current_tokens.append(piece)
        flush()
        return dict(entities)


def apply_entities(record: dict[str, Any], entities: dict[str, list[str]], overwrite: bool = False) -> dict[str, Any]:
    updated = dict(record)
    if entities.get("BRAND") and (overwrite or not updated.get("brand")):
        updated["brand"] = normalize_brand(entities["BRAND"][0])
    if entities.get("MODEL") and (overwrite or not updated.get("model")):
        updated["model"] = " ".join(entities["MODEL"])
    if entities.get("RAM") and (overwrite or updated.get("ram_gb") is None):
        capacities = extract_capacities_gb(" ".join(entities["RAM"]))
        if capacities:
            updated["ram_gb"] = capacities[0]
    if entities.get("STORAGE") and (overwrite or updated.get("storage_gb") is None):
        capacities = extract_capacities_gb(" ".join(entities["STORAGE"]))
        if capacities:
            updated["storage_gb"] = max(capacities)
    if entities.get("COLOR") and (overwrite or not updated.get("colors")):
        updated["colors"] = entities["COLOR"]
    updated["phobert_entities"] = entities
    return updated
