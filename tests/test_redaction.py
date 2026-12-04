import pytest
from fastapi.testclient import TestClient
from pii_redaction.api import create_app
from pii_redaction.inference import Span, Token, reconstruct, redact


def test_unicode_wordpieces_whitespace_and_punctuation():
    text = "🙂 José\tSmith, email a@b.co!"
    tokens = [Token(0, 0, "O", 1), Token(2, 4, "B-GIVENNAME", .9),
              Token(4, 6, "I-GIVENNAME", .8), Token(7, 12, "I-GIVENNAME", .95),
              Token(12, 13, "O", 1), Token(14, 19, "O", 1),
              Token(20, 21, "B-EMAIL", .9), Token(21, 26, "I-EMAIL", .85)]
    spans = reconstruct(text, tokens)
    assert spans == [Span(2, 12, "GIVENNAME", .8), Span(20, 26, "EMAIL", .85)]
    assert text[spans[0].start:spans[0].end] == "José\tSmith"
    assert redact(text, spans) == "🙂 [GIVENNAME], email [EMAIL]!"


def test_bio_boundaries_and_orphan_i():
    tokens = [Token(0, 1, "I-AGE", .9), Token(2, 3, "B-AGE", .9),
              Token(4, 5, "I-CITY", .9), Token(6, 7, "O", 1),
              Token(8, 9, "I-CITY", .9)]
    assert [(s.start, s.end, s.label) for s in reconstruct("1 2 x a y", tokens)] == [
        (0, 1, "AGE"), (2, 3, "AGE"), (4, 5, "CITY"), (8, 9, "CITY")]


def test_non_whitespace_gap_is_not_swallowed():
    spans = reconstruct("a/b", [Token(0, 1, "B-CITY", 1), Token(2, 3, "I-CITY", 1)])
    assert redact("a/b", spans) == "[CITY]/[CITY]"


@pytest.mark.parametrize("text", ["", " \n\t", "Nothing sensitive."])
def test_no_spans_preserves_text(text):
    assert redact(text, []) == text


def test_reject_overlaps_and_out_of_range():
    with pytest.raises(ValueError):
        redact("abc", [Span(0, 2, "AGE", 1), Span(1, 3, "AGE", 1)])
    with pytest.raises(ValueError):
        reconstruct("abc", [Token(0, 4, "B-AGE", 1)])


class Predictor:
    def predict(self, text):
        return [Span(0, 3, "GIVENNAME", .9)] if text.startswith("Ana") else []


def test_api_response_and_lifespan():
    with TestClient(create_app(Predictor())) as client:
        assert client.get("/health").json() == {"status": "ready"}
        response = client.post("/redact", json={"text": "Ana called."})
        assert response.status_code == 200
        assert response.json() == {"redacted_text": "[GIVENNAME] called.", "entities": [
            {"start": 0, "end": 3, "label": "GIVENNAME", "score": .9}]}
        assert client.post("/redact", json={"text": ""}).json()["redacted_text"] == ""


@pytest.mark.parametrize("payload", [{}, {"text": 123}, {"text": None},
    {"text": "secret", "extra": True}, {"text": "secret" * 4000}])
def test_api_validation_does_not_echo_input(payload):
    with TestClient(create_app(Predictor())) as client:
        response = client.post("/redact", json=payload)
        assert response.status_code == 422
        assert "secret" not in response.text

