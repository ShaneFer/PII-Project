"""No model weights needed: test file handling with deterministic fake spans."""
from dataclasses import dataclass
import pymupdf
import pytest
from fastapi.testclient import TestClient
from pii_redaction.api import create_app


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    label: str
    score: float = 0.99


class FakePredictor:
    def predict(self, text):
        target = "john@example.com"
        pos = text.find(target)
        return [] if pos == -1 else [Span(pos, pos + len(target), "EMAIL")]


@pytest.fixture
def client():
    with TestClient(create_app(predictor=FakePredictor())) as instance:
        yield instance


def make_pdf(pages=1, include_email=True):
    document = pymupdf.open()
    for index in range(pages):
        page = document.new_page()
        page.insert_text((72, 72), "Invoice for client", fontsize=11)
        if include_email:
            page.insert_text((72, 95), "Email john@example.com", fontsize=11)
        page.insert_text((72, 118), f"Department Accounting page {index+1}", fontsize=11)
    data = document.tobytes()
    document.close()
    return data


def test_pdf_redaction_removes_underlying_text_and_preserves_layout(client):
    original = make_pdf(2)
    response = client.post('/redact/file', files={'file': ('sample.pdf', original, 'application/pdf')})
    assert response.status_code == 200, response.text
    assert response.headers['content-type'].startswith('application/pdf')
    assert response.headers['x-pii-entity-count'] == '2'
    assert response.headers['cache-control'] == 'no-store'
    with pymupdf.open(stream=response.content, filetype='pdf') as output:
        assert len(output) == 2
        for page in output:
            extracted = page.get_text()
            assert 'john@example.com' not in extracted
            assert 'Department Accounting' in extracted
            assert 'Invoice for client' in extracted
        assert not output.embfile_names()


def test_text_redaction(client):
    response = client.post('/redact/file', files={'file': ('example.txt', b'Email john@example.com; okay', 'text/plain')})
    assert response.status_code == 200
    assert response.text == 'Email [EMAIL]; okay'
    assert response.headers['x-pii-entity-count'] == '1'


def test_invalid_extension_and_encoding(client):
    response = client.post('/redact/file', files={'file': ('example.docx', b'not docx', 'application/octet-stream')})
    assert response.status_code == 422
    response = client.post('/redact/file', files={'file': ('example.txt', b'\xff\xff', 'text/plain')})
    assert response.status_code == 422


def test_file_size_limit(client):
    response = client.post('/redact/file', files={'file': ('example.txt', b'A' * (10 * 1024 * 1024 + 1), 'text/plain')})
    assert response.status_code == 413


def test_scanned_page_is_rejected(client):
    image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 30, 30), False)
    image.clear_with(255)
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_image(pymupdf.Rect(0, 0, 200, 200), stream=image.tobytes('png'))
    uploaded = pdf.tobytes()
    pdf.close()
    response = client.post('/redact/file', files={'file': ('scan.pdf', uploaded, 'application/pdf')})
    assert response.status_code == 422
    assert 'OCR' in response.json()['detail']


def test_pdf_scrubs_metadata_and_attachments(client):
    document = pymupdf.open(stream=make_pdf(), filetype='pdf')
    document.set_metadata({'title': 'Sensitive title', 'author': 'Synthetic Person'})
    document.embfile_add('notes.txt', b'Synthetic attachment')
    uploaded = document.tobytes()
    document.close()
    response = client.post('/redact/file', files={'file': ('original.pdf', uploaded, 'application/pdf')})
    assert response.status_code == 200, response.text
    with pymupdf.open(stream=response.content, filetype='pdf') as output:
        assert output.metadata.get('title') in (None, '')
        assert not output.embfile_names()


def test_pdf_multiline_redaction(client):
    class MultilinePredictor:
        def predict(self, text):
            phrase = 'John\nSmith'
            pos = text.find(phrase)
            return [] if pos < 0 else [Span(pos, pos + len(phrase), 'GIVENNAME')]

    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), 'John', fontsize=12)
    page.insert_text((72, 90), 'Smith', fontsize=12)
    page.insert_text((72, 118), 'Invoice 42', fontsize=12)
    original = document.tobytes()
    document.close()
    with TestClient(create_app(predictor=MultilinePredictor())) as instance:
        response = instance.post('/redact/file', files={'file': ('multiline.pdf', original, 'application/pdf')})
    assert response.status_code == 200, response.text
    with pymupdf.open(stream=response.content, filetype='pdf') as output:
        extracted = output[0].get_text()
        assert 'John' not in extracted
        assert 'Smith' not in extracted
        assert 'Invoice 42' in extracted
