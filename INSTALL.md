# Run the redaction application

Use Python 3.11 or later and Node.js 22.12 or later with npm. Commands below use Windows PowerShell. On macOS or Linux, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. Run commands from the repository root unless indicated.

## 1. Install the backend

```powershell
git clone https://github.com/ShaneFer/PII-Project.git
cd PII-Project
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
```

If you already have a checkout, skip the first two commands. The [Python package](pyproject.toml) includes the document-processing dependencies. CPU inference requires no GPU or external AI service.

## 2. Choose a checkpoint

The repository excludes weights and data. There is no public v2 download configured. If you only need to test the software, skip to [testing](#testing).

**Original v2 export.** If you have access to the recorded run, install its notebook ZIP or use the extracted `model` directory as the source. Substitute your actual path.

```powershell
.\.venv\Scripts\python.exe scripts/install_model.py --source "C:\exports\PII_Training_v2_20261205T065225Z-cf0d25d8.zip"
```

**Already installed.** Check the default directory offline.

```powershell
.\.venv\Scripts\python.exe scripts/install_model.py --verify
```

The [installer](scripts/install_model.py) checks SHA-256 against the [original manifest](experiments/v2/model_sha256.json) for six runtime files. These are `model.safetensors`, `config.json`, `tokenizer.json`, `tokenizer_config.json`, `special_tokens_map.json` and `vocab.txt`. It skips training arguments and data, stages new files before installation, and refuses to overwrite an existing directory. Use `--dest PATH` to select a different location.

If an authorized Hugging Face repository supplies those same six files at its root, use `scripts/install_model.py --repo OWNER/REPOSITORY --revision COMMIT_SHA` with its actual identifier and revision. The Hub client uses its normal local authentication for private repositories. No credentials belong in the frontend.

**Train your own.** Follow the [two notebook runs](docs/training.md#reproduce-training). Export the complete trained model and tokenizer together. New weights will have different hashes. Point the backend at that directory directly instead of using the historical v2 verifier. A base DistilBERT checkpoint lacks the trained PII head.

## 3. Run FastAPI

The default is `models/pii-distilbert-v2`. To change it for the current terminal, set `$env:PII_MODEL_DIR = (Resolve-Path 'path/to/model').Path` before startup. Restart the backend after changing models. The interface's model details describe the recorded v2 experiment even if you select another checkpoint.

```powershell
.\.venv\Scripts\python.exe -m uvicorn pii_redaction.api:app --host 127.0.0.1 --port 8000
```

Check [the health endpoint](http://127.0.0.1:8000/health) for `{"status":"ready"}`. This confirms startup. Use [interactive API documentation](http://127.0.0.1:8000/docs) to inspect the interface.

## 4. Run the web interface

In a second terminal from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open the URL Vite prints, usually [127.0.0.1:5173](http://127.0.0.1:5173/). Select **Recheck** if the API started after the page. Try synthetic text such as `Contact Alex Morgan at alex@example.com.` Then upload a synthetic UTF-8 TXT or searchable PDF and inspect the original and redacted previews. Stop each process with Ctrl+C in its terminal.

## API and limits

| Route | Input | Response |
|---|---|---|
| `GET /health` | None | Readiness JSON |
| `POST /redact` | JSON with only `text`, up to 20,000 Unicode code points | `redacted_text` and `entities` with start, end, label and score |
| `POST /redact/file` | Multipart field `file`, PDF or TXT up to 10 MiB | File bytes, `X-PII-Entity-Count` and `X-PII-Page-Count` |

Test a request in PowerShell:

```powershell
$body = @{ text = 'Contact Alex Morgan at alex@example.com.' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/redact' -ContentType 'application/json' -Body $body
```

Files have a 250,000-character limit and PDFs a 100-page limit. Encrypted or image-only pages can cause rejection. Whole-word PDF redactions may remove adjacent content. Read the [privacy notes](docs/evaluation.md#limits-and-responsible-use) before handling sensitive material.

## Testing

No trained weights, remote API or test dataset are required. Backend integration tests build a tiny local model. Frontend tests simulate network and clipboard behavior.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
cd frontend
npm ci
npm test
npm run build
```

The [CI workflow](.github/workflows/tests.yml) runs both suites and the production build. See [frontend deployment notes](frontend/README.md) for API routing and [research evaluation](docs/evaluation.md#reproduce-the-results) to score actual checkpoints.
