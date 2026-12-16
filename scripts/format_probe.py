"""Paired diagnostic on invented contacts. No benchmark rows or training input."""
import json
from pathlib import Path

from pii_redaction.checkpoint import CHECKPOINT
from pii_redaction.evaluate import evaluate
from pii_redaction.inference import Redactor

FORMATS = {
    "sentence": "Contact {given} {surname} at {email} or call {phone}.",
    "fields": "First name: {given}\nLast name: {surname}\nEmail: {email}\nPhone: {phone}",
    "pipe": "{given}|{surname}|{email}|{phone}",
}
NAMES = ("Alex Morgan", "Casey Bell", "Jordan Park", "Taylor Gray",
         "Riley Brooks", "Jamie Stone", "Sam Lee", "Morgan Hall")


def contacts(template):
    for i, name in enumerate(NAMES):
        given, surname = name.split()
        values = dict(given=given, surname=surname, email=f"contact{i}@example.com",
                      phone=f"416-555-010{i}")
        text = template.format(**values)
        mask = []
        for key, label in zip(values, ("GIVENNAME", "SURNAME", "EMAIL", "TELEPHONENUM")):
            value = values[key]
            start = text.index(value)
            mask.append(dict(start=start, end=start + len(value), label=label))
        yield dict(source_text=text, privacy_mask=mask)


if __name__ == "__main__":
    model = Redactor(CHECKPOINT)
    results = {}
    for style, template in FORMATS.items():
        report = evaluate(contacts(template), model.predict)
        results[style] = {key: report[key] for key in ("examples", "micro", "coverage")}
    Path("experiments/v2/format_probe.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8")
