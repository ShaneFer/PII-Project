"""Offsets always refer to Python Unicode characters in the original string."""
from dataclasses import dataclass
from pathlib import Path
import re
from threading import Lock


@dataclass(frozen=True)
class Token:
    start: int
    end: int
    label: str
    score: float


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    label: str
    score: float


def reconstruct(text: str, tokens: list[Token]) -> list[Span]:
    """Join BIO pieces; repair orphan I as B, never join across non-space gaps.

    Span confidence is the minimum constituent token probability, not calibrated.
    Every B starts a new entity, even when adjacent entities have the same type.
    """
    spans = []
    active = None
    previous_end = 0
    for token in tokens:
        if token.start == token.end:
            continue  # special/padding tokens
        if not 0 <= token.start < token.end <= len(text) or token.start < previous_end:
            raise ValueError("Invalid or overlapping token offsets")
        previous_end = token.end
        if token.label == "O":
            if active:
                spans.append(active)
            active = None
            continue
        if not re.fullmatch(r"[BI]-[A-Z][A-Z0-9_]*", token.label):
            raise ValueError("Expected BIO labels")
        prefix, label = token.label.split("-", 1)
        gap = text[active.end:token.start] if active else ""
        if active and prefix == "I" and active.label == label and (not gap or gap.isspace()):
            active = Span(active.start, token.end, label, min(active.score, token.score))
        else:
            if active:
                spans.append(active)
            active = Span(token.start, token.end, label, token.score)
    if active:
        spans.append(active)
    return spans


def redact(text: str, spans: list[Span]) -> str:
    """Replace validated non-overlapping spans without changing other characters."""
    parts, cursor = [], 0
    for span in sorted(spans, key=lambda s: (s.start, s.end)):
        if not cursor <= span.start < span.end <= len(text):
            raise ValueError("Invalid or overlapping entity spans")
        parts.extend((text[cursor:span.start], f"[{span.label}]"))
        cursor = span.end
    parts.append(text[cursor:])
    return "".join(parts)


class Redactor:
    def __init__(self, model_dir: str | Path, *, stride: int | None = None):
        import torch
        from transformers import AutoModelForTokenClassification, AutoTokenizer

        path = Path(model_dir)
        if not path.is_dir():
            raise FileNotFoundError(f"Model directory missing: {path}. See INSTALL.md for checkpoint setup.")
        self.tokenizer = AutoTokenizer.from_pretrained(path, use_fast=True, local_files_only=True)
        if not self.tokenizer.is_fast:
            raise ValueError("A fast tokenizer is required for character offsets")
        self.model = AutoModelForTokenClassification.from_pretrained(path, local_files_only=True)
        self.model.to("cpu").eval()
        self.labels = {int(k): v for k, v in self.model.config.id2label.items()}
        if set(self.labels) != set(range(self.model.config.num_labels)) or "O" not in self.labels.values():
            raise ValueError("Model config must contain the original complete BIO id2label mapping")
        if any(v != "O" and not re.fullmatch(r"[BI]-[A-Z][A-Z0-9_]*", v) for v in self.labels.values()):
            raise ValueError("Generic LABEL_n mappings are unsafe; export the original training id2label")
        self.max_length = min(int(self.tokenizer.model_max_length), int(self.model.config.max_position_embeddings))
        if stride is None:
            stride = min(128, (self.max_length - self.tokenizer.num_special_tokens_to_add()) // 2)
        if not 0 <= stride < self.max_length - self.tokenizer.num_special_tokens_to_add():
            raise ValueError("stride must be smaller than the usable window")
        self.stride = stride
        self.lock = Lock()
        self.torch = torch

    def predict(self, text: str) -> list[Span]:
        if not text.strip():
            return []
        with self.lock, self.torch.inference_mode():
            encoded = self.tokenizer(
                text, truncation=True, max_length=self.max_length, stride=self.stride,
                return_overflowing_tokens=True, return_offsets_mapping=True,
                return_special_tokens_mask=True,
            )
            # Pick each token's prediction from the window with most context on
            # both sides. Then decode BIO once globally, including window seams.
            selected = {}
            for window, offsets in enumerate(encoded["offset_mapping"]):
                inputs = {key: self.torch.tensor([encoded[key][window]])
                          for key in self.tokenizer.model_input_names if key in encoded}
                probabilities = self.model(**inputs).logits[0].softmax(-1)
                scores, ids = probabilities.max(-1)
                valid = [i for i, (start, end) in enumerate(offsets)
                         if start != end and not encoded["special_tokens_mask"][window][i]]
                for rank, i in enumerate(valid):
                    start, end = offsets[i]
                    context = min(rank, len(valid) - rank - 1)
                    key = (start, end)
                    if key not in selected or context > selected[key][0]:
                        selected[key] = (context, Token(start, end, self.labels[int(ids[i])], float(scores[i])))
            return reconstruct(text, [selected[key][1] for key in sorted(selected)])

