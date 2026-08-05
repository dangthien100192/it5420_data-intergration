from __future__ import annotations

import argparse
import json

import torch
from transformers import AutoModelForTokenClassification, AutoTokenizer


def predict(text: str, model_path: str) -> list[dict]:
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    model = AutoModelForTokenClassification.from_pretrained(model_path).eval()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    encoded = tokenizer(text, return_offsets_mapping=getattr(tokenizer, "is_fast", False), return_tensors="pt", truncation=True).to(device)
    offsets = encoded.pop("offset_mapping", None)
    with torch.inference_mode():
        predicted = model(**encoded).logits.argmax(dim=-1)[0].cpu().tolist()
    tokens = tokenizer.convert_ids_to_tokens(encoded["input_ids"][0].cpu().tolist())
    return [{"token": token, "label": model.config.id2label.get(label, str(label))} for token, label in zip(tokens, predicted)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--text", required=True)
    args = parser.parse_args()
    print(json.dumps(predict(args.text, args.model), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
