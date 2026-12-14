"""Check cross-split overlap on the frozen v2 files. Emit aggregate counts only."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
from statistics import median
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "experiments/v2/split_manifest.json"


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def signature(row):
    """Mask annotated values before comparing templates, ignoring PII categories."""
    text = row["source_text"]
    parts, cursor = [], 0
    for entity in sorted(row["privacy_mask"], key=lambda ent: ent["start"]):
        start, end = entity["start"], entity["end"]
        if not cursor <= start < end <= len(text):
            raise ValueError("Unexpected overlapping or invalid annotation")
        parts.extend([text[cursor:start], " <pii> "])
        cursor = end
    parts.append(text[cursor:])
    template = normalize("".join(parts))
    tokens = re.findall(r"<pii>|\w+|[^\w\s]", template)
    grams = {tuple(tokens[i:i+5]) for i in range(len(tokens) - 4)}
    return normalize(text), template, grams


def compare(reference, query):
    originals = {text for text, _, _ in reference}
    templates = {template for _, template, _ in reference}
    index = defaultdict(list)
    for i, (_, _, grams) in enumerate(reference):
        for gram in grams:
            index[gram].append(i)

    exact = masked = near = eligible = 0
    for text, template, grams in query:
        exact += text in originals
        masked += template in templates
        if not grams:
            continue
        eligible += 1
        # At Jaccard >= 0.8 at most one fifth of the query grams can be absent.
        # Any subset one larger must share at least one gram with every match.
        rare = sorted(grams, key=lambda g: len(index.get(g, ())))[:len(grams) // 5 + 1]
        candidates = {i for g in rare for i in index.get(g, ())}
        for i in candidates:
            other = reference[i][2]
            if 5 * len(grams & other) >= 4 * len(grams | other):
                near += 1
                break
    return dict(records=len(query), normalized_matches=exact, masked_matches=masked,
                eligible_for_five_grams=eligible, jaccard_at_least_0_8=near)


def load(path, expected):
    with path.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != expected:
            raise ValueError(f"Split hash mismatch for {path.name}")
    with path.open(encoding="utf-8") as file:
        rows = [json.loads(line) for line in file if line.strip()]
    counts = dict(records=len(rows), entities=sum(len(r["privacy_mask"]) for r in rows),
                  median_characters=median(len(r["source_text"]) for r in rows),
                  categories=len({e["label"] for r in rows for e in r["privacy_mask"]}))
    return [signature(row) for row in rows], counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train", "validation", "test"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    hashes = json.loads(MANIFEST.read_text(encoding="utf-8"))["sha256"]
    train, train_stats = load(args.train, hashes["train"])
    validation, validation_stats = load(args.validation, hashes["validation"])
    test, test_stats = load(args.test, hashes["test"])
    print(json.dumps({
        "statistics": {"train": train_stats, "validation": validation_stats, "test": test_stats},
        "validation_against_train": compare(train, validation),
        "test_against_train": compare(train, test),
        "test_against_validation": compare(validation, test),
    }, indent=2))


if __name__ == "__main__":
    main()
