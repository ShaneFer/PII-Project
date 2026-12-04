# Personal Information Redaction System

**Transformer-based detection of personally identifiable information (PII) in English text.**

This project fine-tunes **DistilBERT** for named entity recognition (NER), identifying sensitive text spans such as names, emails, phone numbers, addresses, and identification numbers. It is being developed as a CSC413 deep learning project, with the longer-term goal of using the detected spans in an automated text-redaction application.

> **Status:** Trained and evaluated proof of concept. The model detects PII spans; a complete redaction interface, inference API, and deployment are not yet included.

## Current results

The first model was trained on an English-language subset of **Ai4Privacy OpenPII Mini 10K** and evaluated on a held-out test split containing **108 examples** and **934 annotated entities** across **19 PII categories**.

| Metric | Held-out test result |
|---|---:|
| Entity-level precision | **0.7807** |
| Entity-level recall | **0.7698** |
| Entity-level F1 (micro) | **0.7752** |
| Entity-level F1 (macro) | **0.717** |

Evaluation uses `seqeval` with strict IOB2 entity matching. Stronger categories include `EMAIL` (F1 **0.985**), `TELEPHONENUM` (**0.974**) and `DATE` (**0.995**). Weaker categories include `IDCARDNUM` (**0.093**), `DRIVERLICENSENUM` (**0.338**) and `STREET` (**0.471**).

**These are preliminary results on a small synthetic test set, not evidence of reliable anonymization of real documents.**

## Approach

1. Load English examples with annotated PII character spans from the dataset.
2. Tokenize text using the `distilbert-base-uncased` WordPiece tokenizer.
3. Align character spans to token-level **BIO** labels (beginning, inside, outside).
4. Fine-tune `AutoModelForTokenClassification` using PyTorch and Hugging Face Transformers.
5. Evaluate complete predicted entities using precision, recall, F1, and per-category metrics.

**Pilot configuration:** maximum sequence length 512, learning rate `2e-5`, batch size 8, 3 epochs, AdamW optimizer. The publisher's training split was divided into training and validation subsets, while its separate validation split served as a held-out pilot test set. A larger, independently evaluated dataset remains future work.

## Technologies

Python · PyTorch · Hugging Face Transformers/Datasets · DistilBERT · seqeval · Google Colab

## Dataset

[Ai4Privacy OpenPII Mini 10K](https://huggingface.co/datasets/ai4privacy/openpii-masking-mini-10k), a sample of the [OpenPII 1M dataset](https://huggingface.co/datasets/ai4privacy/pii-masking-openpii-1m). Dataset statistics and labels are based on the English-language examples used in the exploratory notebook.

The original text and personal information in these datasets are synthetic. The downloaded dataset is **not** stored in this repository.

## Reproducing the pilot experiment

Training was run in **Google Colab**. The training notebook should be added to this repository before the experiment can be independently reproduced; the README currently documents the configuration and reported outputs only. The notebook uses `torch`, `transformers`, `datasets`, `accelerate`, `seqeval`, and `scikit-learn`.

The model checkpoint is not included here unless separately uploaded. Please do not assume a pretrained checkpoint reproduces the fine-tuned metrics.

## Limitations and next steps

- Expand the training data and use a larger held-out test set.
- Validate character-offset/token alignment and check for synthetic-template overlap between splits.
- Compare against rule-based PII detection and examine false negatives by category.
- Implement span-based text replacement, inference API, and automated tests.
- Evaluate generalization to more varied writing styles before considering any real-world use.

**Privacy caution:** This prototype may miss sensitive information. Do not rely on it as the sole method for anonymizing real personal data.
