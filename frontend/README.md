# CSC413 PII redaction frontend

A compact React + TypeScript interface for the existing `pii_redaction.api:app` FastAPI application. Every redaction uses `POST /redact`; there are no demo predictions or fallback detectors in the application. Test fixtures are used only by Vitest.

## Placement

Place this entire `frontend` directory directly inside your existing repository:

```text
C:\Users\Shane Fernando\Documents\GitHub\PII-Project\
  pii_redaction\api.py
  models\pii-distilbert-v2\
  pyproject.toml
  frontend\
    package.json
    package-lock.json
    src\
    README.md
```

Keep the Python package, model files, and existing root README unchanged. The frontend has its own `.gitignore` for dependencies, build output and local environment settings.

## Windows PowerShell startup

Install Node.js 22.12 or newer (Node 24 LTS recommended), which includes npm. If needed:

```powershell
winget install --id OpenJS.NodeJS.LTS -e
```

Open a new PowerShell window after installation. Check `node --version` and `npm.cmd --version`. The `.cmd` form avoids PowerShell script execution-policy issues; `npm run dev` also works where npm's PowerShell script is allowed.

**Terminal 1 — existing Python API, from the repository root:**

```powershell
Set-Location 'C:\Users\Shane Fernando\Documents\GitHub\PII-Project'
# Only if the existing environment is not already installed:
# py -3 -m venv .venv
# .\.venv\Scripts\python.exe -m pip install -e .
$env:PII_MODEL_DIR = (Resolve-Path '.\models\pii-distilbert-v2').Path
.\.venv\Scripts\python.exe -m uvicorn pii_redaction.api:app --host 127.0.0.1 --port 8000
```

Wait for application startup to complete. Do not move trained weights into `frontend` or its public assets. `PII_MODEL_DIR` is a backend-only variable.

**Terminal 2 — frontend:**

```powershell
Set-Location 'C:\Users\Shane Fernando\Documents\GitHub\PII-Project\frontend'
npm.cmd ci
npm.cmd run dev
```

Open the local URL printed by Vite, normally `http://127.0.0.1:5173`. Vite forwards `/api/health` and `/api/redact` to `http://127.0.0.1:8000/health` and `/redact`. Both servers must be running. No backend CORS changes are needed for this local setup.

Use the API badge's **Recheck** action if you start the backend later. An unavailable health check does not disable submitting a request. Use synthetic input, for example `Hello, my name is Alex Example.` Results depend on the trained model; the UI makes no promise about which entities will be detected.

## Verification

```powershell
npm.cmd test
npm.cmd run build
```

Tests cover the exact API request, empty/over-limit input, Python Unicode offsets (including emoji and combining marks), malformed and overlapping spans, safe error handling, cancellation/stale responses, empty detections and clipboard success/failure. `npm run build` type-checks and produces `dist`.

## Production API configuration

The default API prefix is `/api`. A production web server must route `/api/*` to FastAPI and strip `/api`, while serving `dist`. **The Vite development proxy is not part of the production build.**

Alternatively, set a backend origin or prefix at build time:

```powershell
$env:VITE_API_BASE_URL = 'https://your-api.example.com'
npm.cmd run build
Remove-Item Env:VITE_API_BASE_URL
```

This example URL is a placeholder. For cross-origin hosting, configure FastAPI's CORS middleware to allow your exact frontend origin, POST/GET and the Content-Type header. Use HTTPS on both sides. The existing backend does not enable cross-origin access by default. Rebuild after changing the API base. Never put keys, model paths, or secrets in `VITE_` variables: these are public bundle values.

`npm.cmd run preview` previews the static build only; arrange production API routing separately. This project has not been deployed by these instructions. See [Vite proxy configuration](https://vite.dev/config/server-options#server-proxy) and [build-time environment variables](https://vite.dev/guide/env-and-mode).

## Behavior and privacy

- Input is sent unchanged as `{ "text": "..." }`, with a 20,000 Unicode code-point limit matching the inspected Python API. Whitespace-only input is disabled.
- Response shape: `{ "redacted_text": "...", "entities": [{ "start": 8, "end": 12, "label": "GIVENNAME", "score": 0.95 }] }`. The API's `redacted_text` is displayed and copied verbatim, never reconstructed by the UI.
- Offsets are zero-based and end-exclusive in the **original** text. `Array.from` maps Python code points correctly even when JavaScript UTF-16 string indexes differ. No Unicode normalization or trimming changes submitted text. Combining characters count separately, matching Python.
- Responses are validated before display. Invalid ranges, overlapping spans, invalid scores and malformed payloads produce a safe error. React renders text as text, never as raw HTML.
- Editing or clearing invalidates pending results and aborts the client request. Requests time out after 60 seconds. Client cancellation does not necessarily stop model inference already running on the server.
- Categories are summarized; the original-text highlights and entity table are behind an explicit disclosure because they contain PII. Confidence scores are not calibrated guarantees.
- No user text is written to local/session storage, cookies, URLs, logs, analytics or files by this frontend. No remote fonts, trackers or service worker are included. Data exists in page memory until cleared or the page is closed. This is not a guarantee of secure memory erasure.
- Requests use `cache: 'no-store'` and omit credentials. Server/proxy logging, response caching and retention remain the operator's responsibility. Copying writes only the redacted output to the operating-system clipboard, which may be retained or synced by the OS.
- Detection can miss PII. Review output manually; “no entities” does not mean anonymous. Use synthetic text for demos. The interface is a research prototype, not guaranteed anonymization.

## Troubleshooting

- **API unavailable / network error:** start the Python process above and check its startup output. Confirm the model directory exists and port 8000 is free. Verify `Invoke-RestMethod http://127.0.0.1:8000/health` returns `status: ready`.
- **HTTP 422:** check input length and the backend's JSON schema. Error response bodies are intentionally not displayed because a server may echo private input.
- **Copy unavailable:** clipboard access may require localhost/HTTPS and browser permission. Select and copy the output manually.
- **Model startup fails:** use the existing backend/model installation instructions; the frontend does not train, download or modify weights.
