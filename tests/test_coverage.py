"""Coverage measures annotated code points, independently of entity type."""
import pytest

from pii_redaction.evaluate import evaluate
from pii_redaction.inference import Span


def row(text, *spans):
    return {"source_text": text, "privacy_mask": [
        {"start": a, "end": b, "label": label} for a, b, label in spans
    ]}


def test_wrong_label_and_fragmentation_can_cover_every_character():
    sample = row("ANA 123", (0, 3, "NAME"), (4, 7, "ID"))
    result = evaluate([sample], lambda _: [
        Span(0, 3, "CITY", 1), Span(4, 5, "ID", 1), Span(5, 7, "ID", 1)
    ], example_numbers=[1])
    assert result["micro"]["fn"] == 2
    assert result["examples_by_number"]["1"]["predicted"][0] == (0, 3, "CITY")
    coverage = result["coverage"]
    assert coverage["entities"]["wrong_label"] == 1
    assert coverage["entities"]["other_full"] == 1
    assert coverage["entities"]["full_rate"] == 1
    assert coverage["documents"]["complete_rate"] == 1


def test_partial_miss_and_unannotated_records():
    rows = [row("😀 Ana 42", (2, 5, "NAME"), (6, 8, "AGE")),
            row("Ron", (0, 3, "NAME")), row("abc")]
    def predict(text):
        return [Span(2, 4, "NAME", 1)] if text.startswith("😀") else [Span(0, 3, "NAME", 1)]
    coverage = evaluate(rows, predict)["coverage"]
    assert coverage["characters"] == {
        "annotated": 8, "predicted": 8, "covered": 5, "recall": 5/8, "precision": 5/8
    }
    assert coverage["entities"]["partial"] == coverage["entities"]["uncovered"] == 1
    assert coverage["entities"]["full_rate"] == 1/3
    assert coverage["documents"] == {"annotated": 2, "complete": 1, "complete_rate": .5}


def test_overlapping_positions_count_once_and_gaps_matter():
    sample = row("abcdef", (0, 4, "A"), (3, 5, "B"))
    result = evaluate([sample], lambda _: [
        Span(0, 2, "C", 1), Span(1, 3, "D", 1), Span(4, 6, "E", 1)
    ])["coverage"]
    assert result["characters"]["covered"] == 4
    assert result["characters"]["annotated"] == result["characters"]["predicted"] == 5
    assert result["entities"]["partial"] == 2
    assert result["documents"]["complete"] == 0


def test_zero_denominators_and_invalid_predictions():
    sample = row("ok")
    coverage = evaluate([sample], lambda _: [])["coverage"]
    assert coverage["characters"]["precision"] is None
    assert coverage["characters"]["recall"] is None
    assert coverage["documents"]["complete_rate"] is None
    assert coverage["entities"]["full_rate"] is None
    with pytest.raises(ValueError, match="prediction offsets"):
        evaluate([sample], lambda _: [Span(-1, 1, "NAME", 1)])
    with pytest.raises(ValueError, match="one-based"):
        evaluate([sample], lambda _: [], example_numbers=[2])
