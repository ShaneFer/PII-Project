# Run the redaction application

## Quick start from GitHub

Download and fully extract the repository or clone it. Use a writable folder and 64-bit Python 3.11 or newer with pip and venv. Python 3.12 is recommended.

```powershell
git clone https://github.com/ShaneFer/PII-Project.git
cd PII-Project
python run.py
```

If you downloaded the ZIP, run only the last command in the folder containing `run.py`. Use `python3 run.py` on macOS or Linux. No PowerShell script execution permission is needed.

The first launch installs Python dependencies in `.venv`. The model, tokenizer and interface are included. Wait for **Application startup complete**, then open [the app](http://127.0.0.1:5173/). Check [API readiness](http://127.0.0.1:5173/api/health) if the page cannot connect. Try an invented name and email, then a UTF-8 TXT file or searchable PDF. Press Ctrl+C to stop both services. Subsequent launches reuse the environment.

### Troubleshooting

- If port 5173 is busy, use `python run.py --port 5174` and open the URL printed in the terminal.
- If installing packages fails, check your Python version, internet access and available disk space, then run `python run.py --reinstall`. On Linux, install the matching Python venv package if your system omits it.
- If verification fails, restore the entire [checkpoint/v2](checkpoint/v2/) folder from the same checkout. The [manifest](checkpoint/v2/sha256.json) covers all five weight files, the weight index, tokenizer and config. Keep those files together.
- For missing Windows runtime DLLs, check the [Microsoft Visual C++ x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170).

## Optional developer setup

To rebuild the React interface and run both test suites, install Node.js 22.12+ with npm. Run `.\setup.ps1` and then `.\run.ps1` in PowerShell. On macOS or Linux run `python3 scripts/setup_app.py` and `.venv/bin/python -m scripts.serve`. The following steps cover manual development with live reload.

## 1. Install the backend

```powershell
git clone https://github.com/ShaneFer/PII-Project.git
cd PII-Project
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
```

If you already have a checkout, skip the first two commands. The [Python package](pyproject.toml) includes the document-processing dependencies. CPU inference requires no GPU or external AI service.

## 2. Choose a checkpoint

The app defaults to [checkpoint/v2](checkpoint/v2/). No separate checkpoint installation is required. The optional steps below apply to the historical single-file export or to a new training run. The installer places the historical copy in `models/pii-distilbert-v2`. To use that copy in development, select its path in step 3.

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

The default is `checkpoint/v2`. To change it for the current terminal, set `$env:PII_MODEL_DIR = (Resolve-Path 'path/to/model').Path` before startup. Restart the backend after changing models. The interface's model details describe the recorded v2 experiment even if you select another checkpoint.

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

The routes below use the development API on port 8000. For `run.py`, prefix each route with `/api` and use port 5173.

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

The backend tests verify the bundled model and run one synthetic example through the application. Other integration tests build a tiny local model. No remote API or test dataset is required. Frontend tests simulate network and clipboard behavior.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
cd frontend
npm ci
npm test
npm run build
```

The [CI workflow](.github/workflows/tests.yml) runs both suites and the production build. See [frontend deployment notes](frontend/README.md) for API routing and [research evaluation](docs/evaluation.md#reproduce-the-results) to score actual checkpoints.
