# CSC413 Personal Information Redaction System

Fine-tuned DistilBERT detects 19 categories of personal information. This application loads the existing Colab checkpoint, reconstructs original character spans, and serves redaction through FastAPI. No retraining is required.

## Existing measured result

| Metric | Reported held-out result |
|---|---:|
| Strict entity-level precision | 0.7807 |
| Strict entity-level recall | 0.7698 |
| Strict entity-level F1 | 0.7752 |
| Test examples | 108 synthetic English examples |
| Annotated entities | 934 |
| PII categories | 19 |

These are the user's prior Colab results on OpenPII Mini 10K, not a new evaluation of this application. The notebook used strict IOB2 seqeval scoring after token alignment. The original checkpoint, notebook, and dataset were not available in this workspace. This milestone adds serving code and tests; it makes no accuracy improvement claim.

Labels: AGE, BUILDINGNUM, CITY, CREDITCARDNUMBER, DATE, DRIVERLICENSENUM, EMAIL, GENDER, GIVENNAME, IDCARDNUM, PASSPORTNUM, SEX, SOCIALNUM, STREET, SURNAME, TAXNUM, TELEPHONENUM, TITLE, ZIPCODE. The application reads the actual BIO label IDs from the checkpoint, never guesses their order.

## Export the existing Colab model

If the training session still has `trainer` and `tokenizer`, run:

```python
from google.colab import files
import shutil

# Preserve the exact mapping used during training; do not regenerate its order.
print(trainer.model.config.id2label)
trainer.save_model('/content/pii-distilbert-final')
tokenizer.save_pretrained('/content/pii-distilbert-final')
archive = shutil.make_archive('/content/pii-distilbert-final', 'zip',
                              '/content', 'pii-distilbert-final')
files.download(archive)
```

If the runtime has ended but the earlier save-to-Drive cell succeeded, the checkpoint should be in `MyDrive/CSC413/PII_Model_Pilot/model`. Mount Drive and zip that folder instead:

```python
from google.colab import drive, files
import shutil
drive.mount('/content/drive')
archive = shutil.make_archive('/content/pii-distilbert-final', 'zip',
    '/content/drive/MyDrive/CSC413/PII_Model_Pilot/model')
files.download(archive)
```

Extract the download so the local layout is:

```text
pii-redaction/
  models/
    pii-distilbert-final/
      config.json
      model.safetensors       # or pytorch_model.bin; sharded weights also supported
      tokenizer.json
      tokenizer_config.json
      special_tokens_map.json
      vocab.txt
```

The directory named by `PII_MODEL_DIR` must directly contain `config.json`, tokenizer files, and weights. A tokenizer-only export is insufficient. If config contains `LABEL_0` rather than `O`, `B-AGE`, etc., re-export the original training mapping with the checkpoint; do not infer IDs alphabetically. Only load a checkpoint you trust. Model files and datasets are excluded from Git.

## Install, test, and run (Windows PowerShell)

Open a terminal in this project's `pii-redaction` folder. Python 3.11 or newer is required.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\.venv\Scripts\python.exe -m pytest -q
$env:PII_MODEL_DIR = (Resolve-Path '.\models\pii-distilbert-final').Path
.\.venv\Scripts\python.exe -m uvicorn pii_redaction.api:app --host 127.0.0.1 --port 8000
```

No shell activation is needed. Tests create a tiny local random checkpoint and need no downloaded pretrained weights. The real server deliberately fails startup if the model is missing or its labels are invalid. On macOS/Linux use `.venv/bin/python` and `export PII_MODEL_DIR="$PWD/models/pii-distilbert-final"`.

Open http://127.0.0.1:8000/docs for interactive requests. In a second PowerShell terminal:

```powershell
$body = @{ text = 'Email Ana at ana@example.com.' } | ConvertTo-Json
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/redact' -Method Post -ContentType 'application/json' -Body $body | ConvertTo-Json -Depth 5
```

The response contains `redacted_text` and `entities`, each with `start`, `end`, `label`, and `score`. Actual detections depend on your model. For example, an EMAIL span covering `ana@example.com` is replaced with `[EMAIL]`. Empty input is accepted. Non-string text, extra fields, or more than 20,000 characters returns 422. `GET /health` reports readiness after model loading.

Python use:

```python
from pii_redaction.inference import Redactor, redact
engine = Redactor('models/pii-distilbert-final')
text = 'Email ana@example.com.'
spans = engine.predict(text)
print(redact(text, spans))
```

## Span semantics and limitations

- Offsets are zero-based, end-exclusive Python Unicode character indices into the **original input**. JavaScript clients must account for UTF-16 indexing when emoji are present.
- Fast-tokenizer offsets preserve the original text rather than decoding lowercased WordPieces. Special tokens are excluded. Whitespace inside a multi-token entity is included; all text outside spans is preserved.
- Each `B-` starts a new entity. An orphan or type-changing `I-` starts a new entity as a deliberate defensive repair. This differs from strict IOB2 scoring and must be evaluated separately.
- Long input uses overlapping windows (128-token overlap for the saved 512-position model). Duplicate token offsets use the window with most context on both sides; ties use the earlier window. BIO decoding runs once across the resulting token stream. Window disagreement can still split or misclassify entities.
- Confidence is the minimum predicted token probability in a span, not calibrated probability of correctness. No confidence threshold silently drops detected PII.
- Inference runs on CPU, one window at a time, with concurrent model calls serialized. The model loads once at startup and only from local files.
- This is a local demonstration, not guaranteed anonymization. Missed PII remains in the output. The 108-example synthetic result does not establish real-document performance. The app does not explicitly log request bodies or echo them in validation errors. Before any hosted deployment, add authentication, transport security, request-body/concurrency limits at the server boundary, and review infrastructure logging.

Implementation references: [Hugging Face tokenizer offsets and overflow](https://huggingface.co/docs/transformers/internal/tokenization_utils) and [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/).

## Evaluation and baseline tools

Export the **existing held-out split** from your original Colab notebook. Do not re-split it or substitute training examples:

```python
import json
from google.colab import files
with open('/content/test.jsonl', 'w', encoding='utf-8') as f:
    for row in data['test']:
        f.write(json.dumps({'source_text': row['source_text'],
                            'privacy_mask': row['privacy_mask']}, ensure_ascii=False) + '\n')
files.download('/content/test.jsonl')
```

Put it in `data/test.jsonl`, then run from the project folder:

```powershell
.\.venv\Scripts\python.exe -m pii_redaction.evaluate data/test.jsonl --backend regex
.\.venv\Scripts\python.exe -m pii_redaction.evaluate data/test.jsonl --backend model --model-dir models/pii-distilbert-final
```

Both report micro and per-category precision, recall, F1, TP, FP, FN, and support. Matches require exact original character boundaries **and** entity label. Duplicate documents and invalid gold offsets are rejected. This new character-span evaluation is not directly interchangeable with the earlier token-aligned strict seqeval result: it includes the full annotation spans and uses the application decoder.

The included baseline is intentionally EMAIL-only. All other gold categories count as misses in the overall score. Its `score=1` is a placeholder, not a probability. No real-data baseline result has been measured here.

Next experiment: preserve the original pilot checkpoint and split; audit annotation/token alignment and synthetic template overlap; create and freeze larger English train/validation/test manifests; choose settings using validation only; report both exact character-span and strict BIO metrics on the final untouched test set, with per-category errors and baseline comparison. Dataset expansion and retraining have not been performed in this milestone.

## Project files

Verification in this workspace: **20 tests passed** on Python 3.14.3, PyTorch 2.14.0, Transformers 4.57.6, FastAPI 0.165.1, Starlette 1.10.0, pytest 9.2.0, and httpx 0.29.0. One upstream warning notes that Starlette is deprecating its httpx test-client integration. Tests use deterministic classifier outputs in a tiny generated checkpoint; they do not validate your trained model's accuracy. Dependency ranges in `pyproject.toml` are compatibility bounds, not a full lockfile.

- `pii_redaction/inference.py`: local model loader, windowed prediction, BIO reconstruction, redaction.
- `pii_redaction/api.py`: FastAPI lifecycle, validation, `/redact`, and `/health`.
- `pii_redaction/evaluate.py`: exact-span evaluation and EMAIL regex baseline.
- `tests/`: API, span logic, offline model loading, long-input, and metric tests.

Keep your original training/exploration notebooks alongside this application when adding it to GitHub. No repository was modified or published automatically.
