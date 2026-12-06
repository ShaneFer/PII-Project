# PII Project: Document Upload Add-on

This add-on extends the existing local FastAPI + DistilBERT v2 app. The trained model and text endpoint remain unchanged.

## Included

- `pii_redaction/documents.py`: UTF-8 TXT and searchable PDF processing
- `pii_redaction/document_routes.py`: `POST /redact/file` multipart upload endpoint
- `pii_redaction/api.py`: updated existing API with the new route included. Uses v2 as its default model path if `PII_MODEL_DIR` is unset.
- `frontend/src/components/DocumentUpload.tsx` and `.css`: upload UI with download, loading, validation, and errors
- `tests/test_documents_upload.py`: synthetic-file integration tests
- `frontend/vite-proxy-example.txt`: Vite proxy configuration snippet

## Install in your existing project

1. Back up your `pii_redaction/api.py` if you have local changes that are not committed. Copy the `pii_redaction/` Python files into your project, replacing `api.py` only if it matches the existing GitHub version.
2. Copy `frontend/src/components/DocumentUpload.tsx` and `DocumentUpload.css` into your existing React frontend. Do **not** replace your existing `App.tsx` or Vite configuration.
3. Either copy the supplied `pyproject.toml` (if yours is unchanged), or add these dependencies to your existing `[project].dependencies` list:

   - `"pymupdf>=1.25,<2"`
   - `"python-multipart>=0.0.20"`

4. From the project root in Windows PowerShell:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -e ".[test]"
   $env:PII_MODEL_DIR = (Resolve-Path '.\models\pii-distilbert-v2').Path
   .\.venv\Scripts\python.exe -m pytest -q
   .\.venv\Scripts\python.exe -m uvicorn pii_redaction.api:app --host 127.0.0.1 --port 8000
   ```

5. Integrate the new UI in `frontend/src/App.tsx`:

   ```tsx
   import DocumentUpload from './components/DocumentUpload';
   // In the rendered JSX, beside your existing text redaction interface:
   <DocumentUpload />
   ```

6. Confirm the existing Vite development proxy rewrites `/api` to the backend root, using the supplied `frontend/vite-proxy-example.txt`. In a second PowerShell terminal:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

7. Open the URL printed by Vite (commonly `http://localhost:5173`), upload a **synthetic** PDF containing an example email, and download `redacted.pdf`. Open the output and try copying/searching for the redacted email: it should be absent.

## API

`POST /redact/file` with multipart field named `file`. Returns downloadable PDF or TXT. Response headers: `X-PII-Entity-Count`, `X-PII-Page-Count`, and `Cache-Control: no-store`.

- Accepted: searchable `.pdf`, UTF-8 `.txt`
- Limits: 10 MiB per file, PDF maximum 100 pages, maximum 250,000 extracted characters
- PDF: per-page model inference with existing sliding-window tokenization; entity character offsets mapped to PDF **word rectangles**, black rectangles applied as native PDF redactions, original layout retained
- The application does not intentionally persist uploaded files. FastAPI/Starlette multipart parsing may temporarily spool larger files to disk; temporary files are closed after processing. This is not a guarantee of forensic disk erasure.
- Metadata, XML metadata, JavaScript, embedded files, links, hidden text, and form values are scrubbed from output PDF using PyMuPDF's `Document.scrub()`.

## Important safety limits

This is an **experimental tool, not a certified anonymization solution**. False negatives remain possible. Redaction uses word-level boxes: if part of a word is detected, the entire word is redacted. Images or scanned PDF pages need OCR; pages with no selectable text but embedded images are rejected. Other images alongside selectable text are **not** analyzed, nor are arbitrary vector shapes. Complex text encoding, column reading order, and digital signatures may not be preserved. PDF output needs human review, including for invisible, embedded, and graphical data.

PyMuPDF is offered under AGPLv3 or commercial terms. Review its licensing obligations before publishing or offering the application as a service. No paid API or subscription is required for local testing.

### The original `.docx` request

`.docx` input is **not included** in this first add-on because preserving Word formatting and completely removing hidden/tracked-change content requires additional document-specific safeguards. Add after validating PDF and TXT behavior.
