# Personal Information Redaction Tool

Find and redact personal information in English text, searchable PDFs and UTF-8 text files. A locally loaded DistilBERT model detects 19 categories of personally identifiable information (PII). Review the detections, compare the original with the result, then copy the text or download a redacted file.

**Review before sharing.** On 1,500 held-out synthetic English records, v2 achieved **91.12% exact-span F1**. It still left at least one annotated character uncovered in **310 records**. Performance on real documents is unknown.

![The running app identifies a fictional name, email, phone number, city and date, then replaces them with category tags.](docs/screenshots/text.png)

*Text review with a synthetic itinerary and real v2 predictions. [See the document comparison and download view](docs/screenshots/document.png).*

## Run locally

Use Python 3.11+ and Node.js 22.12+. The application requires a trained checkpoint. **Weights and datasets are excluded from Git.** The [installation guide](INSTALL.md) covers installing a verified export, training your own model and running tests without weights.

From the repository root in PowerShell, with v2 already in `models/pii-distilbert-v2`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe scripts/install_model.py --verify
.\.venv\Scripts\python.exe -m uvicorn pii_redaction.api:app --host 127.0.0.1 --port 8000
```

In a second terminal, run `cd frontend`, `npm ci`, then `npm run dev`. Open [the local app](http://127.0.0.1:5173/) and check for **Service connected**.

## How it works

The [React and TypeScript interface](frontend/README.md) sends requests to [FastAPI](pii_redaction/api.py). PyTorch and Hugging Face Transformers run the same model on the backend for both input modes. Text and TXT use category replacements. For PDFs, PyMuPDF applies redactions to whole words touched by a detection.

![The browser sends text or files to FastAPI. Both routes use a local model and return either JSON or redacted file bytes.](docs/figures/system.svg)

*Figure 1. The backend performs inference wherever it runs. Only a local backend keeps processing on your machine.*

<details>
<summary><strong>Model architecture, data and training curve</strong></summary>

The [model](docs/training.md) has **66,392,871 parameters** across embeddings (23,835,648), six transformer blocks (42,527,232) and a 39-label classifier (29,991). Each token receives a beginning, inside or outside label. The decoder uses character offsets to reconstruct entities across overlapping windows.

![WordPiece tokenization, embeddings, six transformer blocks, token classification and BIO decoding](docs/figures/model.svg)

*Figure 2. Forward pass and offset-based decoding.*

V2 continued training from v1 on 20,000 synthetic English examples from [Ai4Privacy OpenPII](https://huggingface.co/datasets/ai4privacy/pii-masking-openpii-1m). Another 1,000 examples selected the checkpoint, and 1,500 were held out for testing. The pipeline excludes repeated normalized text across splits and aligns character annotations to fully enclosed tokens.

![Training loss across 25 logged intervals and validation loss after each epoch](docs/figures/training-loss.svg)

*Figure 3. Two more epochs at a learning rate of 0.00001 and effective batch size of 16. The second epoch had the higher validation F1. [Training settings and selection rationale](docs/training.md#training-and-checkpoint-selection).*

</details>

## Results

Both checkpoints ran on the same 12,335 annotated entities. A match requires the exact character boundaries and category. Complete coverage means predictions covered every annotated character in a record, regardless of label.

| Model | Precision | Recall | Exact-span F1 | Records with complete coverage |
|---|---:|---:|---:|---:|
| DistilBERT v1 | 66.69% | 77.19% | 71.56% | 877 / 1,500 |
| DistilBERT v2 | 89.81% | 92.46% | **91.12%** | **1,190 / 1,500** |

Training data, learning rate, batch size and training duration changed together. Their individual contributions to the 19.56 percentage point F1 gain remain unknown.

**Two recorded predictions** illustrate the difference between a correct label and a safe result. These are excerpts from the [frozen test records](experiments/v2/coverage.json).

| Record | Expected output | Model output | Outcome |
|---|---|---|---|
| 1 | `From: [GIVENNAME] [SURNAME]` | `From: [GIVENNAME] [SURNAME]` | All 8 entities matched |
| 17 | `[CITY] ([ZIPCODE])` | `Perdue ([ZIPCODE])` | 11 of 12 matched. The city remained visible. |

[Evaluation and error analysis](docs/evaluation.md) covers partial redactions, label errors, an email baseline and a formatting experiment. [Reproduce the measurements](docs/evaluation.md#reproduce-the-results).

## Limits and responsible use

A missed location combined with a date could identify someone in a shared report. Check both versions before release. The model can miss names and identifiers or remove useful text. It does not inspect text inside images or vector artwork. Scanned PDFs and DOCX are unsupported. [Privacy and document limitations](docs/evaluation.md#limits-and-responsible-use).

## Author

**Shane Fernando** developed this project independently at the University of Toronto for CSC413. Work included dataset preparation, model training and evaluation, the inference and document pipelines, the API, the web interface and automated testing.
