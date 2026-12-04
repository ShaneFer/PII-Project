"""Exact character-span evaluation for exported OpenPII JSONL."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from .inference import Redactor, Span


def regex_baseline(text):
    # Deliberately narrow EMAIL-only baseline. Overall metrics include every gold
    # label; unsupported categories count as misses, not excluded examples.
    pattern = r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w-])"
    return [Span(m.start(), m.end(), "EMAIL", 1.) for m in re.finditer(pattern, text)]


def metrics(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else 0.
    recall = tp / (tp + fn) if tp + fn else 0.
    return {"precision": precision, "recall": recall,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.,
            "tp": tp, "fp": fp, "fn": fn, "support": tp + fn}


def evaluate(rows, predict):
    counts, examples = {}, 0
    seen = set()
    for row in rows:
        text = row["source_text"]
        if not isinstance(text, str):
            raise ValueError("source_text must be a string")
        if text in seen:
            raise ValueError("Duplicate source_text in evaluation data")
        seen.add(text)
        gold = set()
        for entity in row["privacy_mask"]:
            start, end, label = entity["start"], entity["end"], entity["label"]
            if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
                raise ValueError("Invalid gold character offsets")
            if not isinstance(label, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]*", label):
                raise ValueError("Invalid entity label")
            key = (start, end, label)
            if key in gold:
                raise ValueError("Duplicate gold annotation")
            gold.add(key)
        predicted = {(s.start, s.end, s.label) for s in predict(text)}
        for name, group in (("tp", gold & predicted), ("fp", predicted - gold), ("fn", gold - predicted)):
            for _, _, label in group:
                counts.setdefault(label, Counter())[name] += 1
        examples += 1
    if not examples:
        raise ValueError("Evaluation data is empty")
    total = sum(counts.values(), Counter())
    return {"examples": examples, "metric": "exact character span and label",
            "micro": metrics(total["tp"], total["fp"], total["fn"]),
            "per_category": {label: metrics(c["tp"], c["fp"], c["fn"])
                             for label, c in sorted(counts.items())}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--backend", choices=["model", "regex"], default="model")
    parser.add_argument("--model-dir", default="models/pii-distilbert-final")
    args = parser.parse_args()
    predict = regex_baseline if args.backend == "regex" else Redactor(args.model_dir).predict
    with args.data.open(encoding="utf-8") as source:
        report = evaluate((json.loads(line) for line in source if line.strip()), predict)
    report["backend"] = args.backend
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

