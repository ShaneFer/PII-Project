import pytest
from pii_redaction.evaluate import evaluate, regex_baseline
from pii_redaction.inference import Span


def test_exact_boundary_and_label_required():
    rows = [{"source_text": "Ana 42", "privacy_mask": [
        {"start": 0, "end": 3, "label": "GIVENNAME"}, {"start": 4, "end": 6, "label": "AGE"}]}]
    result = evaluate(rows, lambda text: [Span(0, 2, "GIVENNAME", 1), Span(4, 6, "AGE", 1)])
    assert result["micro"]["f1"] == .5
    assert result["micro"]["tp"] == 1
    assert result["micro"]["fp"] == 1
    assert result["micro"]["fn"] == 1


def test_regex_counts_unsupported_labels_as_misses():
    row = {"source_text": "a@b.co Ana", "privacy_mask": [
        {"start": 0, "end": 6, "label": "EMAIL"}, {"start": 7, "end": 10, "label": "GIVENNAME"}]}
    report = evaluate([row], regex_baseline)
    assert report["micro"]["recall"] == .5
    assert report["per_category"]["GIVENNAME"]["fn"] == 1
    with pytest.raises(ValueError, match="Duplicate"):
        evaluate([row, row], regex_baseline)


def test_empty_evaluation_rejected():
    with pytest.raises(ValueError, match="empty"):
        evaluate([], regex_baseline)
