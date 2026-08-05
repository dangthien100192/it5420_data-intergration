from __future__ import annotations

import argparse
import inspect
import json

from datasets import Dataset
from transformers import (
    AutoModelForTokenClassification,
    AutoTokenizer,
    DataCollatorForTokenClassification,
    Trainer,
    TrainingArguments,
)


def read_jsonl(path):
    with open(path, encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def encode_example(example, tokenizer, label2id, max_length):
    input_ids = [tokenizer.cls_token_id or tokenizer.bos_token_id]
    labels = [-100]
    for word, tag in zip(example["tokens"], example["ner_tags"]):
        pieces = tokenizer.tokenize(str(word)) or [tokenizer.unk_token]
        piece_ids = tokenizer.convert_tokens_to_ids(pieces)
        input_ids.extend(piece_ids)
        label_id = label2id[tag] if isinstance(tag, str) else int(tag)
        labels.extend([label_id] + [-100] * (len(piece_ids) - 1))
        if len(input_ids) >= max_length - 1:
            break
    input_ids.append(tokenizer.sep_token_id or tokenizer.eos_token_id)
    labels.append(-100)
    input_ids = input_ids[:max_length]
    labels = labels[:max_length]
    return {"input_ids": input_ids, "attention_mask": [1] * len(input_ids), "labels": labels}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-file", required=True, help='JSONL: {"tokens": [...], "ner_tags": [...]}')
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--model", default="vinai/phobert-base-v2")
    parser.add_argument("--labels", default="O,B-BRAND,I-BRAND,B-MODEL,I-MODEL,B-RAM,I-RAM,B-STORAGE,I-STORAGE,B-COLOR,I-COLOR")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    labels = args.labels.split(",")
    label2id = {label: index for index, label in enumerate(labels)}
    rows = read_jsonl(args.train_file)
    if len(rows) < 20:
        raise SystemExit("Token classification requires at least 20 labeled sentences")
    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=False)
    encoded = [encode_example(row, tokenizer, label2id, args.max_length) for row in rows]
    dataset = Dataset.from_list(encoded).train_test_split(test_size=0.15, seed=args.seed)
    model = AutoModelForTokenClassification.from_pretrained(
        args.model,
        num_labels=len(labels),
        id2label={index: label for label, index in label2id.items()},
        label2id=label2id,
    )
    kwargs = {
        "output_dir": args.output_dir,
        "num_train_epochs": args.epochs,
        "per_device_train_batch_size": args.batch_size,
        "per_device_eval_batch_size": args.batch_size * 2,
        "learning_rate": 3e-5,
        "save_strategy": "epoch",
        "report_to": "none",
        "seed": args.seed,
    }
    parameters = inspect.signature(TrainingArguments.__init__).parameters
    kwargs["eval_strategy" if "eval_strategy" in parameters else "evaluation_strategy"] = "epoch"
    training_args = TrainingArguments(**kwargs)
    trainer_kwargs = {
        "model": model,
        "args": training_args,
        "train_dataset": dataset["train"],
        "eval_dataset": dataset["test"],
        "data_collator": DataCollatorForTokenClassification(tokenizer),
    }
    trainer_parameters = inspect.signature(Trainer.__init__).parameters
    trainer_kwargs["processing_class" if "processing_class" in trainer_parameters else "tokenizer"] = tokenizer
    trainer = Trainer(**trainer_kwargs)
    trainer.train()
    trainer.save_model(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)


if __name__ == "__main__":
    main()
