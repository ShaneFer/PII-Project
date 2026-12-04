"""Offline integration using a tiny random model; this does not measure PII accuracy."""
import pytest
import torch
from transformers import DistilBertConfig, DistilBertForTokenClassification, DistilBertTokenizerFast
from pii_redaction.inference import Redactor
from pii_redaction.api import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def checkpoint(tmp_path):
    vocab = tmp_path / "vocab.txt"
    vocab.write_text("[PAD]\n[UNK]\n[CLS]\n[SEP]\n[MASK]\nhello\nana\n", encoding="utf-8")
    tokenizer = DistilBertTokenizerFast(vocab_file=str(vocab), model_max_length=12)
    tokenizer.save_pretrained(tmp_path)
    config = DistilBertConfig(vocab_size=7, max_position_embeddings=12,
        n_layers=1, n_heads=2, dim=16, hidden_dim=32, num_labels=3,
        id2label={0: "O", 1: "B-GIVENNAME", 2: "I-GIVENNAME"},
        label2id={"O": 0, "B-GIVENNAME": 1, "I-GIVENNAME": 2})
    model = DistilBertForTokenClassification(config)
    with torch.no_grad():
        model.classifier.weight.zero_()
        model.classifier.bias.copy_(torch.tensor([0., 0., 10.]))
    model.save_pretrained(tmp_path)
    return tmp_path


def test_local_loading_long_text_and_original_offsets(checkpoint):
    engine = Redactor(checkpoint, stride=4)
    text = "🙂 " + "hello " * 30 + "ana"
    spans = engine.predict(text)
    assert len(spans) == 1
    assert (spans[0].start, spans[0].end) == (0, len(text))
    assert spans[0].label == "GIVENNAME"
    assert engine.predict("\n ") == []


def test_api_loads_checkpoint_at_startup(checkpoint, monkeypatch):
    monkeypatch.setenv("PII_MODEL_DIR", str(checkpoint))
    with TestClient(create_app()) as client:
        assert client.post("/redact", json={"text": "ana"}).json()["redacted_text"] == "[GIVENNAME]"


def test_missing_model_fails_startup(tmp_path, monkeypatch):
    monkeypatch.setenv("PII_MODEL_DIR", str(tmp_path / "missing"))
    with pytest.raises(FileNotFoundError), TestClient(create_app()):
        pass


def test_generic_labels_rejected(checkpoint):
    import json
    config_path = checkpoint / "config.json"
    config = json.loads(config_path.read_text())
    config["id2label"] = {str(i): f"LABEL_{i}" for i in range(3)}
    config_path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="BIO"):
        Redactor(checkpoint, stride=4)
