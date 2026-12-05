# Personal Information Redaction System

Identifies and redacts personally identifiable information (PII) in English text using a fine-tuned DistilBERT model and a FastAPI service.

The latest checkpoint, **v2**, achieved **91.12% micro F1** under exact character-span and label matching on 1,500 held-out synthetic English examples. This is an experimental redaction system; it does not guarantee anonymization.

## Features

- Fine-tuned DistilBERT BIO token classification for 19 PII categories.
- Reconstruction of predicted entities using character offsets in the original text.
- Category-specific replacements such as `[EMAIL]`, preserving text outside detected spans.
- Overlapping token windows for text longer than the model's context window.
- FastAPI `POST /redact` and `GET /health` endpoints.
- Exact-span evaluation with micro and per-category precision, recall, F1, and error counts.
- An EMAIL-only regex baseline and an existing suite of 20 passing automated tests.

**Supported categories:** `AGE`, `BUILDINGNUM`, `CITY`, `CREDITCARDNUMBER`, `DATE`, `DRIVERLICENSENUM`, `EMAIL`, `GENDER`, `GIVENNAME`, `IDCARDNUM`, `PASSPORTNUM`, `SEX`, `SOCIALNUM`, `STREET`, `SURNAME`, `TAXNUM`, `TELEPHONENUM`, `TITLE`, `ZIPCODE`.

## Architecture

The model uses `distilbert-base-uncased` with a token classification head. BIO labels indicate the beginning (`B`) and continuation (`I`) of an entity, or text outside an entity (`O`).

```text
Original text
  -> Fast tokenizer and overlapping token windows
  -> DistilBERT encoder and token classification head
  -> Token predictions selected across overlapping windows
  -> BIO decoding and original-character span reconstruction
  -> Redacted text and structured entity detections
```

For repeated tokens in overlapping windows, the inference pipeline selects the prediction with the most context on both sides, then reconstructs entities globally. Offsets refer to Python Unicode characters in the original input: `start` is inclusive and `end` is exclusive. Accurate offset handling does not mean every predicted entity boundary is correct.

The implementation uses Python, PyTorch, Hugging Face Transformers, FastAPI, Uvicorn, and pytest. Inference loads a local checkpoint and runs on CPU.

## Illustrative Demo

Input:

```text
Contact John Smith at john@example.com.
```

Illustrative redacted output:

```text
Contact [GIVENNAME] [SURNAME] at [EMAIL].
```

This demonstrates the output format, not a recorded model prediction. Actual detections depend on the checkpoint and input.

## Measured Results

Both checkpoints were directly evaluated on **the same 1,500 held-out synthetic English examples**, containing **12,335 annotated PII spans**, in `data/test_v2.jsonl`. A true positive requires an exact match of the start offset, end offset, and category; partial boundary matches receive no credit.

| Micro metric | DistilBERT v1 | DistilBERT v2 |
|---|---:|---:|
| Precision | 66.69% | 89.81% |
| Recall | 77.19% | 92.46% |
| F1 | 71.56% | **91.12%** |
| True positives | 9,521 | 11,405 |
| False positives | 4,755 | 1,294 |
| False negatives | 2,814 | 930 |

V2 improves exact-span F1 by **19.56 percentage points**. Unrounded measurements are preserved below:

| Checkpoint | Precision | Recall | F1 |
|---|---:|---:|---:|
| v1 | 0.6669235079854301 | 0.7718686663964329 | 0.7155687497651347 |
| v2 | 0.8981022127726592 | 0.9246047831374139 | 0.9111608212830551 |

### Selected v2 category results

| Category | Exact-span F1 | Interpretation |
|---|---:|---|
| DATE | 0.9980 | Strong on this test set |
| EMAIL | 0.9939 | Strong on this test set |
| CREDITCARDNUMBER | 0.9973 | Strong on this test set |
| ZIPCODE | 0.9942 | Strong on this test set |
| GIVENNAME | 0.7942 | Remaining weakness |
| SURNAME | 0.7764 | Remaining weakness |
| DRIVERLICENSENUM | 0.7154 | Remaining weakness |
| IDCARDNUM | 0.7353 | Remaining weakness |

These measurements describe this synthetic benchmark, not general real-world privacy protection. V2 still missed 930 annotated spans and produced 1,294 false-positive spans.

### Historical evaluation

V1 previously achieved **0.7752 strict BIO F1** on an older **108-example mini test set**. That result uses a different evaluation representation and test set, so it is not interchangeable with the exact character-span results above and is not used to calculate the v1-to-v2 improvement.

The regex baseline detects **EMAIL only**. In all-category evaluation, other annotated categories count as misses. No regex score on the current 1,500-example test set is reported here.

## Installation and API Use

Requirements: **Python 3.11 or newer**, pip, and a compatible local fine-tuned checkpoint with its tokenizer and original BIO label mappings. The commands below run from the repository root in Windows PowerShell.

### Install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
```

Using the virtual environment's Python directly avoids requiring environment activation.

### Configure the checkpoint

The local checkpoint directories are:

```text
models/
  pii-distilbert-v1/
  pii-distilbert-v2/
```

Each checkpoint must contain model weights, configuration, and tokenizer files exported together, including the original BIO `id2label` mapping. Generic `LABEL_n` mappings are rejected. A public checkpoint download is not provided by this README; you need the corresponding local model files to run inference or reproduce the model results.

### Start the API with v2

```powershell
$env:PII_MODEL_DIR = (Resolve-Path '.\models\pii-distilbert-v2').Path
.\.venv\Scripts\python.exe -m uvicorn pii_redaction.api:app --host 127.0.0.1 --port 8000
```

Set `PII_MODEL_DIR` explicitly: the current code's fallback path is the older `models/pii-distilbert-final`, not either versioned directory. Restart the server after changing checkpoints.

Open the [interactive API documentation](http://127.0.0.1:8000/docs).

### Submit text

In another PowerShell terminal:

```powershell
$body = @{ text = 'Contact John at john@example.com.' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/redact' -ContentType 'application/json' -Body $body
```

`POST /redact` accepts a JSON object containing only a `text` string, with a maximum of 20,000 characters. It returns `redacted_text` and `entities` with original-input offsets, labels, and scores.

Illustrative response, including illustrative confidence scores:

```json
{
  "redacted_text": "Contact [GIVENNAME] at [EMAIL].",
  "entities": [
    {"start": 8, "end": 12, "label": "GIVENNAME", "score": 0.95},
    {"start": 16, "end": 32, "label": "EMAIL", "score": 0.99}
  ]
}
```

A span's score is the minimum probability among its constituent token predictions; it is not a calibrated probability that the entity is correct.

### Check readiness

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health'
```

`GET /health` returns `{"status":"ready"}` after successful startup and model initialization. It does not assess detection accuracy.

## Reproducibility and Evaluation

### Data and training context

Training uses synthetic English data from the [Ai4Privacy OpenPII dataset](https://huggingface.co/datasets/ai4privacy/pii-masking-openpii-1m). Character-level annotations are aligned to tokenizer outputs for BIO training.

The v2 fine-tuning experiment used **20,000 English training examples** and **1,000 validation examples**, with a separate **1,500-example test set**. Reproducing the comparison requires the same exported test file and the corresponding v1 and v2 checkpoints. Split sizes alone are insufficient to recreate identical splits or training results.

### Run the exact-span evaluator

Evaluate both models on the same file:

```powershell
.\.venv\Scripts\python.exe -m pii_redaction.evaluate data/test_v2.jsonl --backend model --model-dir models/pii-distilbert-v1
.\.venv\Scripts\python.exe -m pii_redaction.evaluate data/test_v2.jsonl --backend model --model-dir models/pii-distilbert-v2
```

Run the EMAIL-only baseline:

```powershell
.\.venv\Scripts\python.exe -m pii_redaction.evaluate data/test_v2.jsonl --backend regex
```

The evaluator reports micro and per-category metrics plus true-positive, false-positive, false-negative, and support counts. Input is UTF-8 JSONL, with each record containing `source_text` and a `privacy_mask` list of `start`, `end`, and `label` annotations. It rejects duplicate source texts within the evaluation file; this does not establish that training and test data have no shared templates or near-duplicates.

For future experiments, preserve split identifiers, dataset revision, random seeds, training settings, dependency versions, checkpoint identifiers, and raw evaluation output. Audit overlap across training, validation, and test splits, and reserve new held-out data for subsequent model selection.

### Run automated tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The existing suite has **20 passing tests** covering span reconstruction, redaction, API behavior, model loading, overlapping-window processing, and evaluation. Model integration tests use a **tiny test checkpoint**. Passing these tests verifies software behavior; it does not measure the trained model's PII detection accuracy.

Core repository components are `pii_redaction/`, `tests/`, and `pyproject.toml`. Model checkpoints and evaluation data are separate local inputs.

## Privacy Limitations

- **Missed PII:** Sensitive information can remain in the output. Detection and redaction do not guarantee anonymization or prevent re-identification from context.
- **Over-redaction:** False positives can remove useful, non-sensitive information.
- **Synthetic English evaluation:** Results do not establish performance on real documents, other languages, unseen formats, or different domains.
- **Residual category errors:** Names and identification numbers remain important weaknesses despite the overall improvement.
- **Uncalibrated scores:** Confidence scores should not be interpreted as privacy guarantees.
- **Sensitive inputs and metadata:** Local inference alone does not establish end-to-end security. Handle input text, returned entities, application logs, and stored outputs as potentially sensitive.

Use this as an academic prototype and evaluate it for the intended context before relying on its output.

## Next Steps

- Analyze boundary errors and false negatives for names and identification numbers.
- Audit shared templates and near-duplicates across dataset splits.
- Evaluate on independently sourced, appropriately authorized data and new document formats.
- Test performance across document lengths, punctuation patterns, and window boundaries.
- Compare hybrid regex/model detection and alternative training configurations on validation data.
- Record complete experiment settings and evaluate confidence calibration.

## Acknowledgments

- [Hugging Face Transformers](https://huggingface.co/docs/transformers)
- [Ai4Privacy OpenPII](https://huggingface.co/datasets/ai4privacy/pii-masking-openpii-1m)
- [FastAPI](https://fastapi.tiangolo.com/)

**Author:** Shane Fernando  
University of Toronto | CSC413: Neural Networks and Deep Learning
