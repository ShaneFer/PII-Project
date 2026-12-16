"""Verify the repository checkpoint before installing or importing ML dependencies."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT = ROOT / "checkpoint" / "v2"
WEB = ROOT / "frontend" / "bundle"


def verify_checkpoint(folder=CHECKPOINT):
    hashes = json.loads((folder / "sha256.json").read_text(encoding="utf-8"))
    index = "model.safetensors.index.json"
    for name in ("config.json", "tokenizer.json", "tokenizer_config.json",
                 "special_tokens_map.json", "vocab.txt", index):
        if name not in hashes:
            raise ValueError(f"Missing checksum for {name}")
    for name, expected in hashes.items():
        with (folder / name).open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                raise ValueError(f"SHA-256 mismatch for {name}")
    weights = json.loads((folder / index).read_text(encoding="utf-8"))["weight_map"]
    if not weights or set(weights.values()) != {n for n in hashes if n.endswith(".safetensors")}:
        raise ValueError("The weight index does not match the checkpoint manifest.")
    if (folder / "model.safetensors").exists():
        raise ValueError("Unexpected single-file weights in the sharded checkpoint directory.")
    return hashes
