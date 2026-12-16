"""Exact entity matching and label-independent coverage for OpenPII JSONL."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from .checkpoint import CHECKPOINT, verify_checkpoint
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


def coverage_counts(text, gold, predicted):
    """Count Unicode positions once, even across adjacent or overlapping spans."""
    annotated = bytearray(len(text))
    removed = bytearray(len(text))
    boundaries = set()
    for start, end, _ in predicted:
        if not 0 <= start < end <= len(text):
            raise ValueError("Invalid prediction offsets")
        removed[start:end] = b"\x01" * (end - start)
        boundaries.add((start, end))

    counts = Counter()
    for start, end, label in gold:
        annotated[start:end] = b"\x01" * (end - start)
        covered = removed.count(1, start, end)
        if (start, end, label) in predicted:
            counts["exact"] += 1
        elif (start, end) in boundaries:
            counts["wrong_label"] += 1
        elif covered == end - start:
            counts["other_full"] += 1
        elif covered:
            counts["partial"] += 1
        else:
            counts["uncovered"] += 1

    counts["annotated"] = annotated.count(1)
    counts["predicted"] = removed.count(1)
    counts["covered"] = sum(a & b for a, b in zip(annotated, removed))
    counts["annotated_documents"] = int(bool(gold))
    counts["complete"] = int(bool(gold) and counts["covered"] == counts["annotated"])
    return counts


def summarize_coverage(counts):
    def ratio(n, d):
        return n / d if d else None

    full = counts["exact"] + counts["wrong_label"] + counts["other_full"]
    total = full + counts["partial"] + counts["uncovered"]
    return {
        "characters": {
            "annotated": counts["annotated"], "predicted": counts["predicted"],
            "covered": counts["covered"],
            "recall": ratio(counts["covered"], counts["annotated"]),
            "precision": ratio(counts["covered"], counts["predicted"]),
        },
        "entities": {
            "total": total, "fully_covered": full, "full_rate": ratio(full, total),
            "exact": counts["exact"], "wrong_label": counts["wrong_label"],
            "other_full": counts["other_full"], "partial": counts["partial"],
            "uncovered": counts["uncovered"],
        },
        "documents": {
            "annotated": counts["annotated_documents"], "complete": counts["complete"],
            "complete_rate": ratio(counts["complete"], counts["annotated_documents"]),
        },
    }


def evaluate(rows, predict, *, example_numbers=()):
    example_numbers = set(example_numbers)
    counts, examples = {}, 0
    coverage = Counter()
    selected = {}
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
        coverage.update(coverage_counts(text, gold, predicted))
        if examples + 1 in example_numbers:
            selected[str(examples + 1)] = {"gold": sorted(gold), "predicted": sorted(predicted)}
        for name, group in (("tp", gold & predicted), ("fp", predicted - gold), ("fn", gold - predicted)):
            for _, _, label in group:
                counts.setdefault(label, Counter())[name] += 1
        examples += 1
    if not examples:
        raise ValueError("Evaluation data is empty")
    total = sum(counts.values(), Counter())
    if len(selected) != len(example_numbers):
        raise ValueError("Example numbers must be within the file (one-based)")
    return {"examples": examples, "metric": "exact character span and label",
            "coverage": summarize_coverage(coverage),
            **({"examples_by_number": selected} if selected else {}),
            "micro": metrics(total["tp"], total["fp"], total["fn"]),
            "per_category": {label: metrics(c["tp"], c["fp"], c["fn"])
                             for label, c in sorted(counts.items())}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--backend", choices=["model", "regex"], default="model")
    parser.add_argument("--model-dir", type=Path, default=CHECKPOINT)
    parser.add_argument("--examples", nargs="+", type=int, default=[],
                        help="Include offsets and labels for selected one-based records")
    parser.add_argument("--output", type=Path, help="Write JSON to a file instead of stdout")
    args = parser.parse_args()
    if args.output and args.output.resolve() == args.data.resolve():
        parser.error("Choose a separate output path to preserve the evaluation data.")
    predict = regex_baseline if args.backend == "regex" else Redactor(args.model_dir).predict
    with args.data.open(encoding="utf-8") as source:
        report = evaluate((json.loads(line) for line in source if line.strip()), predict,
                          example_numbers=args.examples)
    report["backend"] = args.backend
    with args.data.open("rb") as data:
        report["data_sha256"] = hashlib.file_digest(data, "sha256").hexdigest()
    weights = args.model_dir / "model.safetensors"
    if args.backend == "model" and weights.is_file():
        with weights.open("rb") as saved:
            report["weights_sha256"] = hashlib.file_digest(saved, "sha256").hexdigest()
    elif args.backend == "model" and args.model_dir.resolve() == CHECKPOINT:
        report["checkpoint_sha256"] = verify_checkpoint()
    output = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    else:
        print(output)


if __name__ == "__main__":
    main()

