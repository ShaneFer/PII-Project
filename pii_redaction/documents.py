"""Offline redaction of UTF-8 TXT and text-based PDF documents.

PDF geometry is mapped at *word* granularity. If the detector marks any part
of a PDF word, that entire PDF word is permanently redacted. This is safer
than attempting to cover a substring with guessed font metrics, but can remove
adjacent non-PII text inside the same word.

Not an anonymization guarantee: image-only/scanned documents, sensitive text
inside images/vector shapes, model false negatives, and unusual PDF encodings
require independent review.
"""
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PAGES = 100
MAX_DOCUMENT_CHARS = 250_000


class DocumentError(ValueError):
    """A user-facing, PII-free description of an unsupported document."""


class Predictor(Protocol):
    def predict(self, text: str): ...


@dataclass(frozen=True)
class RedactedDocument:
    content: bytes
    mime_type: str
    download_name: str
    entity_count: int
    page_count: int


def redact_document(data: bytes, filename: str, predictor: Predictor) -> RedactedDocument:
    from .inference import redact

    if not isinstance(data, bytes) or not data:
        raise DocumentError("Please upload a nonempty document.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise DocumentError("File exceeds the 10 MiB upload limit.")
    extension = Path(filename or "").suffix.lower()
    if extension == ".txt":
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise DocumentError("TXT files must use UTF-8 encoding.") from exc
        if len(text) > MAX_DOCUMENT_CHARS:
            raise DocumentError("Document exceeds the 250,000-character text limit.")
        spans = predictor.predict(text)
        output = redact(text, spans).encode("utf-8")
        return RedactedDocument(output, "text/plain; charset=utf-8", "redacted.txt", len(spans), 1)
    if extension == ".pdf":
        if not data[:1024].lstrip().startswith(b"%PDF-"):
            raise DocumentError("The uploaded file is not a valid PDF.")
        return _redact_pdf(data, predictor)
    raise DocumentError("Supported formats: searchable .pdf and UTF-8 .txt. DOCX and scanned PDFs are not supported yet.")


def _page_words(page):
    """Return reconstructed NLP text with character-offset-to-word geometry."""
    import pymupdf

    words = page.get_text("words", sort=True)
    pieces: list[str] = []
    mapped: list[tuple[int, int, pymupdf.Rect]] = []
    offset = 0
    previous = None
    for item in words:
        x0, y0, x1, y1, word, block, line, number = item[:8]
        if not word:
            continue
        if previous is not None:
            same_block = block == previous[0]
            same_line = same_block and line == previous[1]
            separator = " " if same_line else "\n" if same_block else "\n\n"
            pieces.append(separator)
            offset += len(separator)
        start = offset
        pieces.append(word)
        offset += len(word)
        mapped.append((start, offset, pymupdf.Rect(x0, y0, x1, y1)))
        previous = (block, line)
    return "".join(pieces), mapped


def _redact_pdf(data: bytes, predictor: Predictor) -> RedactedDocument:
    import pymupdf

    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise DocumentError("PDF could not be opened. Check that the file is valid and not damaged.") from exc
    try:
        if document.needs_pass or document.is_encrypted:
            raise DocumentError("Password-protected PDFs are not supported.")
        if not 1 <= len(document) <= MAX_PAGES:
            raise DocumentError("PDF exceeds the 100-page limit or has no pages.")

        # Preflight all pages before processing any of them, so scanned pages
        # cannot silently pass through the pipeline unchanged.
        pages: list[tuple[str, list]] = []
        total_chars = 0
        for page in document:
            text, mapped = _page_words(page)
            if not text.strip() and page.get_image_info():
                raise DocumentError(
                    "An image-only page was detected. OCR/scanned PDFs are not supported."
                )
            total_chars += len(text)
            if total_chars > MAX_DOCUMENT_CHARS:
                raise DocumentError("PDF exceeds the 250,000-character extraction limit.")
            pages.append((text, mapped))

        count = 0
        for page, (text, mapped) in zip(document, pages):
            if not text.strip():
                continue
            spans = predictor.predict(text)
            chosen: dict[tuple[float, float, float, float], pymupdf.Rect] = {}
            for span in spans:
                if not 0 <= span.start < span.end <= len(text):
                    raise DocumentError("The detection model produced invalid text offsets.")
                # Map each entity to all PDF words intersecting the predicted
                # character interval. For multi-line entities this yields
                # multiple independent rectangles.
                for start, end, rect in mapped:
                    if start < span.end and span.start < end:
                        chosen[tuple(rect)] = rect
            # Refuse to report a successful redaction when an entity couldn't
            # be mapped to any PDF word box.
            if spans and not chosen:
                raise DocumentError("Detected text could not be located on the PDF page.")
            count += len(spans)
            for rect in chosen.values():
                page.add_redact_annot(rect, fill=(0, 0, 0), cross_out=False)
            if chosen:
                page.apply_redactions(
                    images=pymupdf.PDF_REDACT_IMAGE_PIXELS,
                    graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
                    text=pymupdf.PDF_REDACT_TEXT_REMOVE,
                )
                # Verify no PDF text remains within the intended black boxes.
                remaining = page.get_text("words")
                for candidate in remaining:
                    candidate_rect = pymupdf.Rect(candidate[:4])
                    if any((candidate_rect & rect).get_area() > 0.01 for rect in chosen.values()):
                        raise DocumentError("PDF redaction could not be verified; no file was exported.")

        # Remove metadata, XML metadata, embedded files, JavaScript, links,
        # annotations, hidden text, and form values. Signatures are invalidated.
        document.scrub()
        pdf_bytes = document.tobytes(garbage=4, deflate=True, encryption=pymupdf.PDF_ENCRYPT_NONE)
        return RedactedDocument(pdf_bytes, "application/pdf", "redacted.pdf", count, len(document))
    finally:
        document.close()
