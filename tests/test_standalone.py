"""Check the GitHub download and the single-port layout without Node."""
import re

import pytest
from fastapi.testclient import TestClient
from pii_redaction.api import create_app
from pii_redaction.checkpoint import WEB, verify_checkpoint
from pii_redaction.inference import Span


class FakeModel:
    def predict(self, text):
        return [Span(0, 4, "GIVENNAME", 1)]


def test_repository_app_works_offline(monkeypatch):
    monkeypatch.delenv("PII_MODEL_DIR", raising=False)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    verify_checkpoint()
    with TestClient(create_app(web_dir=WEB)) as client:
        html = client.get("/").text
        assets = re.findall(r'(?:src|href)="(/[^"]+)"', html)
        assert any(url.endswith(".js") for url in assets)
        assert all(client.get(url).status_code == 200 for url in assets)
        result = client.post("/api/redact", json={"text": "Contact Alex Smith at alex@example.com."})
        assert result.json()["redacted_text"] == "Contact [GIVENNAME] [SURNAME] at [EMAIL]."


def test_wrong_checkpoint_fails_before_loading(tmp_path):
    from pii_redaction.checkpoint import CHECKPOINT
    (tmp_path / "sha256.json").write_bytes((CHECKPOINT / "sha256.json").read_bytes())
    (tmp_path / "config.json").write_text("modified")
    with pytest.raises(ValueError, match="SHA-256 mismatch for config.json"):
        verify_checkpoint(tmp_path)


def test_built_ui_and_api_share_origin(tmp_path):
    web = tmp_path / "dist"
    web.mkdir()
    (web / "index.html").write_text("<h1>Redaction</h1>")
    (web / "redaction.svg").write_text("<svg/>")
    (tmp_path / "private.txt").write_text("outside the static root")
    with TestClient(create_app(FakeModel(), web_dir=web)) as client:
        assert client.get("/").text == "<h1>Redaction</h1>"
        assert client.get("/redaction.svg").status_code == 200
        assert client.get("/private.txt").status_code == 404
        assert client.get("/api/health").json() == {"status": "ready"}
        result = client.post("/api/redact", json={"text": "Alex wrote."})
        assert result.json()["redacted_text"] == "[GIVENNAME] wrote."
        invalid = client.post("/api/redact", json={"secret": "private"})
        assert invalid.status_code == 422 and "private" not in invalid.text
        assert "text string" in invalid.json()["detail"]
        file = client.post("/api/redact/file", files={"file": ("note.txt", b"Alex wrote.")})
        assert file.content == b"[GIVENNAME] wrote."
