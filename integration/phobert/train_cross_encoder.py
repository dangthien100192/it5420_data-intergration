from __future__ import annotations

import argparse
import inspect

import numpy as np
import pandas as pd
from datasets import Dataset
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from transformers import AutoModelForSequenceClassification, AutoTokenizer, Trainer, TrainingArguments


def metrics(prediction):
    logits, labels = prediction
    pred = np.argmax(logits, axis=-1)
    return {
        "accuracy": accuracy_score(labels, pred),
        "precision": precision_score(labels, pred, zero_division=0),
        "recall": recall_score(labels, pred, zero_division=0),
        "f1": f1_score(labels, pred, zero_division=0),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-file", required=True, help="CSV: text_a,text_b,label")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--model", default="vinai/phobert-base-v2")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--validation-size", type=float, default=0.15)
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    frame = pd.read_csv(args.train_file).dropna(subset=["text_a", "text_b", "label"])
    frame["label"] = frame["label"].astype(int)
    if len(frame) < 20 or frame["label"].nunique() < 2:
        raise SystemExit("PhoBERT cross-encoder requires at least 20 rows and both labels")

    train_frame, test_frame = train_test_split(
        frame[["text_a", "text_b", "label"]],
        test_size=args.validation_size,
        random_state=args.seed,
        stratify=frame["label"],
    )
    split = {
        "train": Dataset.from_pandas(train_frame, preserve_index=False),
        "test": Dataset.from_pandas(test_frame, preserve_index=False),
    }
    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=True)

    def tokenize(batch):
        return tokenizer(batch["text_a"], batch["text_b"], truncation=True, max_length=args.max_length)

    split = {name: dataset.map(tokenize, batched=True) for name, dataset in split.items()}
    model = AutoModelForSequenceClassification.from_pretrained(args.model, num_labels=2)
    training_kwargs = {
        "output_dir": args.output_dir,
        "num_train_epochs": args.epochs,
        "per_device_train_batch_size": args.batch_size,
        "per_device_eval_batch_size": args.batch_size * 2,
        "learning_rate": 2e-5,
        "weight_decay": 0.01,
        "save_strategy": "epoch",
        "load_best_model_at_end": True,
        "metric_for_best_model": "f1",
        "report_to": "none",
        "seed": args.seed,
        "logging_steps": 10,
    }
    parameters = inspect.signature(TrainingArguments.__init__).parameters
    training_kwargs["eval_strategy" if "eval_strategy" in parameters else "evaluation_strategy"] = "epoch"
    training_args = TrainingArguments(**training_kwargs)
    trainer_kwargs = {
        "model": model,
        "args": training_args,
        "train_dataset": split["train"],
        "eval_dataset": split["test"],
        "compute_metrics": metrics,
    }
    trainer_parameters = inspect.signature(Trainer.__init__).parameters
    trainer_kwargs["processing_class" if "processing_class" in trainer_parameters else "tokenizer"] = tokenizer
    trainer = Trainer(**trainer_kwargs)
    trainer.train()
    trainer.save_model(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)


if __name__ == "__main__":
    main()
