# Personal Information Redaction System

**Transformer-Based PII Detection and Text Anonymization**

An NLP application that automatically identifies and redacts personally identifiable information (PII) from text using a fine-tuned DistilBERT Transformer.

The system detects 19 categories of sensitive information, including names, email addresses, phone numbers, addresses, and identification numbers. It combines a deep learning inference pipeline with a FastAPI backend for automated text redaction.

Developed independently as a CSC413 (Neural Networks and Deep Learning) project at the University of Toronto.

## Features

- **Transformer-Based PII Detection:** Fine-tuned DistilBERT for token-level named entity recognition (NER).
- **19 Entity Categories:** Supports personal identifiers, contact information, locations, and other annotated attributes.
- **Automated Text Redaction:** Replaces detected entities with category-specific placeholders while preserving surrounding text.
- **REST API:** FastAPI backend with a `POST /redact` endpoint.
- **Long-Text Processing:** Supports inputs exceeding the model's context window through overlapping token windows.
- **Model Evaluation:** Entity-level precision, recall, F1, per-category analysis, and rule-based baseline comparison.
- **Automated Testing:** 20 tests covering inference components, redaction logic, API behaviour, and evaluation.

## Example

**Input:**

```text
Contact John Smith at john@example.com.
```

**Illustrative redacted output:**

```text
Contact [GIVENNAME] [SURNAME] at [EMAIL].
```

The application returns both the redacted text and structured entity detections, including character offsets, labels, and model confidence scores.

Actual predictions depend on the trained model.

## Model Architecture

The system uses `distilbert-base-uncased`, fine-tuned for named entity recognition using the BIO tagging scheme.

```text
Input Text
    |
    v
DistilBERT Tokenizer
    |
    v
Transformer Encoder
    |
    v
Token Classification Layer
    |
    v
BIO Entity Predictions
    |
    v
Character Span Reconstruction
    |
    v
Redacted Text
```

Each input token is assigned a label indicating whether it begins an entity (`B`), continues an entity (`I`), or falls outside an entity (`O`).

The inference pipeline converts token predictions into character offsets in the original text. Detected spans are subsequently replaced with appropriate placeholders.

### Technologies

- **Language:** Python
- **Deep Learning:** PyTorch, Hugging Face Transformers
- **Model:** DistilBERT
- **Backend:** FastAPI, Uvicorn
- **Evaluation:** seqeval, custom exact-span evaluator
- **Testing:** pytest

## Dataset

The model was trained using the [Ai4Privacy OpenPII dataset](https://huggingface.co/datasets/ai4privacy/pii-masking-openpii-1m).

The initial implementation uses the English-language portion of the OpenPII Mini 10K subset.

| Property | Value |
|---|---:|
| English examples | 1,256 |
| Annotated entities | 10,859 |
| PII categories | 19 |
| Held-out test examples | 108 |
| Test-set annotated entities | 934 |

The dataset contains synthetic text with character-level annotations identifying sensitive information.

Annotations are converted into BIO labels aligned with the DistilBERT tokenizer for supervised token classification.

## Model Performance

The trained model was evaluated on 108 held-out synthetic English examples containing 934 annotated entities.

### Evaluation Results

| Metric | Precision | Recall | F1 |
|---|---:|---:|---:|
| DistilBERT (strict BIO evaluation) | 78.07% | 76.98% | **77.52%** |
| DistilBERT (exact character-span evaluation) | 66.48% | 76.87% | **71.30%** |
| EMAIL regex baseline (all categories) | 94.03% | 6.75% | 12.59% |

The two DistilBERT evaluations measure different outputs. Strict BIO evaluation measures token-aligned entity predictions, whereas exact character-span evaluation requires the predicted entity type and original text boundaries to match the ground truth.

The regex baseline detects only email addresses and therefore has limited recall across the full set of 19 categories.

For EMAIL detection specifically:

| Model | EMAIL F1 |
|---|---:|
| DistilBERT | **98.53%** |
| Regex baseline | 93.33% |

### Key Findings

The Transformer achieves strong performance on structured entities, including dates, email addresses, telephone numbers, and postal codes.

Performance is weaker on certain identification numbers, street names, and context-dependent personal attributes.

These errors highlight challenges associated with limited training data, similar entity patterns, and exact-span reconstruction.

Because the evaluation uses synthetic data and a relatively small test set, the results do not establish reliable anonymization of real-world documents.

## Installation

### Requirements

- Python 3.11 or newer
- pip
- A compatible fine-tuned DistilBERT checkpoint

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
cd YOUR_REPOSITORY
```

Replace the placeholder URL with your actual GitHub repository address.

### 2. Create a virtual environment

**Windows PowerShell:**

```powershell
python -m venv .venv
```

### 3. Install dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
```

### 4. Configure the model

Place the exported trained model and tokenizer files inside:

```text
models/
└── pii-distilbert-final/
    ├── config.json
    ├── model.safetensors
    ├── tokenizer.json
    ├── tokenizer_config.json
    └── vocab.txt
```

The checkpoint must contain the original BIO label mappings used during training.

Model weights and datasets are excluded from this repository. The model can be recreated using the project's training code and the linked dataset.

### 5. Start the API

```powershell
$env:PII_MODEL_DIR = (Resolve-Path '.\models\pii-distilbert-final').Path

.\.venv\Scripts\python.exe -m uvicorn pii_redaction.api:app --host 127.0.0.1 --port 8000
```

Open the interactive API documentation:

**http://127.0.0.1:8000/docs**

## API Usage

### `POST /redact`

Submit text for PII identification and redaction.

**Request:**

```json
{
  "text": "Contact John at john@example.com."
}
```

**Illustrative response:**

```json
{
  "redacted_text": "Contact [GIVENNAME] at [EMAIL].",
  "entities": [
    {
      "start": 8,
      "end": 12,
      "label": "GIVENNAME",
      "score": 0.95
    },
    {
      "start": 16,
      "end": 32,
      "label": "EMAIL",
      "score": 0.99
    }
  ]
}
```

Confidence values above are illustrative, not measured predictions.

### `GET /health`

Returns the application's readiness status after model initialization.

## Testing and Evaluation

Run automated tests:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The project includes 20 automated tests covering redaction functionality, span reconstruction, model loading, API behaviour, and evaluation.

To reproduce the exact-span benchmark, export the original held-out dataset to `data/test.jsonl` and run:

**DistilBERT evaluation:**

```powershell
.\.venv\Scripts\python.exe -m pii_redaction.evaluate data/test.jsonl --backend model --model-dir models/pii-distilbert-final
```

**Regex baseline:**

```powershell
.\.venv\Scripts\python.exe -m pii_redaction.evaluate data/test.jsonl --backend regex
```

The evaluation reports micro-averaged and per-category precision, recall, F1, and entity-level error counts.

## Limitations

- **False negatives:** The model can fail to identify sensitive information, leaving it exposed.
- **False positives:** Ordinary text may be incorrectly classified and redacted.
- **Synthetic training data:** Performance on the dataset may not generalize to real documents.
- **Limited evaluation size:** The initial test set contains 108 English examples.
- **Confidence calibration:** Reported scores are not calibrated probabilities of correct detection.

This project is an experimental NLP application and should not be relied upon as a guaranteed privacy or anonymization solution.

## Future Improvements

- Expand training using a larger English subset of OpenPII.
- Improve recall and precision for poorly performing PII categories.
- Investigate token-boundary errors and model misclassifications.
- Compare additional Transformer architectures and training configurations.
- Add a user-facing web interface for interactive redaction.
- Containerize and deploy the application.

## Acknowledgments

- [Hugging Face Transformers](https://huggingface.co/docs/transformers)
- [Ai4Privacy OpenPII Dataset](https://huggingface.co/datasets/ai4privacy/pii-masking-openpii-1m)
- [FastAPI](https://fastapi.tiangolo.com/)

**Author:** Shane Fernando  
University of Toronto | CSC413: Neural Networks and Deep Learning

