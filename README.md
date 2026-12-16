# Personal Information Redaction Tool

Find and redact personal information in English text, searchable PDFs and UTF-8 text files. A locally loaded DistilBERT model detects 19 categories of personally identifiable information (PII). Review the detections, compare the original with the result, then copy the text or download a redacted file.

**Review before sharing.** On 1,500 held-out synthetic English records, v2 achieved **91.12% exact-span F1**. It still left at least one annotated character uncovered in **310 records**. Performance on real documents is unknown.

![The running app identifies a fictional name, email, phone number, city and date, then replaces them with category tags.](docs/screenshots/text.png)

*Text review with a synthetic itinerary and real v2 predictions. [See the document comparison and download view](docs/screenshots/document.png).*

## Run the application

Use **64-bit Python 3.11 or newer** with pip and venv. Python 3.12 is recommended. The first launch needs internet access to install Python packages. The [trained v2 model](checkpoint/v2/) and [built web interface](frontend/bundle/) are in this repository. No Node.js, GPU, dataset, model account or training step is required.

1. Choose **Code → Download ZIP** on GitHub and extract the entire folder, or clone the repository with Git.
2. Open a terminal in the folder containing `run.py` and run one command.

   | Platform | Command |
   |---|---|
   | Windows | `python run.py` |
   | macOS or Linux | `python3 run.py` |

3. Wait for **Application startup complete**, then open **[http://127.0.0.1:5173](http://127.0.0.1:5173/)**. Keep the terminal open during use.
4. Try `Contact Alex Smith at alex@example.com.` and click **Redact Text**. The expected output is `Contact [GIVENNAME] [SURNAME] at [EMAIL].`

Press **Ctrl+C** to stop. Run the same command to restart offline. The launcher creates a project-local `.venv`, verifies the bundled model and serves the interface and API together. [Troubleshooting, development setup and tests](INSTALL.md).

## How it works

The [React and TypeScript interface](frontend/README.md) sends requests to [FastAPI](pii_redaction/api.py). PyTorch and Hugging Face Transformers run the same model on the backend for both input modes. Text and TXT use category replacements. For PDFs, PyMuPDF applies redactions to whole words touched by a detection.

![The browser sends text or files to FastAPI. Both routes use a local model and return either JSON or redacted file bytes.](docs/figures/system.svg)

*Figure 1. The backend performs inference wherever it runs. Only a local backend keeps processing on your machine.*

## Model architecture and parameter count

The [model](docs/training.md) has **66,392,871 parameters** across embeddings (23,835,648), six transformer blocks (42,527,232) and a 39-label classifier (29,991). Each token receives a beginning, inside or outside label. The decoder uses character offsets to reconstruct entities across overlapping windows.

![WordPiece tokenization, embeddings, six transformer blocks, token classification and BIO decoding](docs/figures/model.svg)

*Figure 2. Forward pass and offset-based decoding.*

## Dataset, split and preprocessing

The [v1 pilot](PII_Training_v1.ipynb) used English examples from [Ai4Privacy Mini](https://huggingface.co/datasets/ai4privacy/openpii-masking-mini-10k). [V2](PII_Training_v2.ipynb) continued training on synthetic English text from [Ai4Privacy OpenPII](https://huggingface.co/datasets/ai4privacy/pii-masking-openpii-1m). Each v2 split contains all 19 PII categories. Ai4Privacy / Ai Suisse SA publishes both datasets under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The repository includes preprocessing and training code, aggregate results and illustrative test excerpts. The dataset files are excluded.

| V2 split | Records | Annotated entities | Median characters per record |
|---|---:|---:|---:|
| Training | 20,000 | 162,550 | 330 |
| Validation | 1,000 | 7,860 | 319.5 |
| Test | 1,500 | 12,335 | 337.5 |
| **Total** | **22,500** | **182,745** | — |

*Table 1. [Verified split statistics](experiments/v2/split_audit.json). A test record contains 8.22 annotated entities on average.*

**Sampling.** The pipeline filtered for English and sampled the publisher's training partition with seed 42. It drew 2,500 records from the publisher's validation partition with seed 43, shuffled them with seed 44 and reserved the first 1,000 for validation and the remaining 1,500 for testing.

**Overlap checks.** The pipeline excluded English text from the pinned Mini snapshot and rejected duplicate text after Unicode normalization, case folding and whitespace cleanup. The [cross-split audit](docs/evaluation.md#split-overlap) found no normalized duplicates, identical masked templates or pairs with five-token Jaccard similarity of 0.80 or higher. These checks can miss paraphrases and related templates. The original pilot did not pin its Mini revision.

**Token labels.** The WordPiece tokenizer preserved offsets into the original text and capped training sequences at 512 tokens. BIO tagging marks the first token of an entity with `B-`, subsequent tokens with `I-` and text outside entities with `O`. For example, a two-token city receives `B-CITY` and `I-CITY`. Only fully enclosed tokens receive entity labels. The loss ignores special tokens, padding and ambiguous or partially overlapping tokens. [Preprocessing details](docs/training.md#data-and-preprocessing).

## Hyperparameter selection and training curve

| Setting | V1 pilot | V2 continued training |
|---|---|---|
| Starting weights | `distilbert-base-uncased` with a new classifier | Trained v1 model and classifier |
| Learning rate | 0.00002 | 0.00001 |
| Epochs | 3 | 2 additional |
| Effective batch size | 8 | 16 |
| Weight decay | 0.01 | 0.01 |
| Warmup | Trainer default | 6% of optimizer steps |

*Table 2. [Training settings](docs/training.md#training-and-checkpoint-selection) for the two runs.*

The settings were chosen heuristically. V2 halved the learning rate to make smaller updates to the trained weights. Accumulating gradients over two batches of eight doubled the effective batch size while keeping each forward pass at eight examples. There was no controlled hyperparameter sweep.

**Checkpoint selection** used strict BIO F1 on the validation set. V2 improved from 91.63% after epoch 1 to 92.43% after epoch 2, so the second checkpoint (step 2,500) was retained. The held-out test results below use character spans after decoding.

![Training loss across 25 logged intervals and validation loss after each epoch](docs/figures/training-loss.svg)

*Figure 3. Training loss fell from 0.1702 to 0.0435 across [25 logged intervals](experiments/v2/training_history.json). The two orange markers show validation loss at the end of each epoch.*

## Results

Both checkpoints ran on the same 1,500 synthetic English test records with 12,335 annotated entities. An exact match requires both character boundaries and the category to agree. Micro F1 combines precision and recall using counts pooled across all categories. Complete coverage means predictions covered every annotated character in a record, regardless of label.

| Model | Precision | Recall | Exact-span F1 | Records with complete coverage |
|---|---:|---:|---:|---:|
| DistilBERT v1 | 66.69% | 77.19% | 71.56% | 877 / 1,500 |
| DistilBERT v2 | 89.81% | 92.46% | **91.12%** | **1,190 / 1,500** |

*Table 3. V2 gained 19.56 percentage points in exact-span F1. Training data, learning rate, batch size and duration changed together, so the comparison cannot isolate their individual effects.*

### Where the model succeeds and fails

V2 matched 11,405 entities exactly, achieving **91.12% F1** on a task where even a one-character boundary error loses credit. [Category scores](docs/evaluation.md#category-results) show where that result comes from. Dates and email addresses accounted for 2,392 annotations and scored 99.80% and 99.39% F1, respectively. Recurring punctuation may help the model recognize both formats.

For email addresses, a [regular expression](experiments/v2/email_baseline.json) already achieved 97.36% F1. V2 found 894 of 898 annotated emails, compared with 867 for the rule, and reduced extra detections from 16 to 7. This comparison covers email only. The 19-category comparison against v1 gives a broader measure of the improvement.

Given names and surnames accounted for **515 of the 930 annotations without an exact match**. F1 was 77.64% for surnames and 71.54% for driver's licence numbers. Names can resemble ordinary words, and different identifiers can share a format. In test record 42, for example, the model located an ID card number exactly but labeled it as a driver's licence number.

**A high character score can hide a missed detail.** V2 covered 99.52% of annotated characters and fully covered 97.10% of entities. Yet **310 of 1,500 records (20.67%)** retained at least one annotated character. Even complete coverage cannot rule out identifying details the annotations missed.

### Two predictions from the held-out test set

V2 processed each full synthetic record. The expected redaction uses the dataset annotations, and the model output uses the [predicted spans](experiments/v2/coverage.json). Both excerpts use one-based record numbers.

#### Record 1 · All 8 entities matched

The sender line and borrower details contain all eight annotated entities. The memo heading, recipient, subject and closing sentence are omitted.

| Version | Sender and borrower details |
|---|---|
| Original input | From: Sietske Rose-Mary Centorbi<br>Key data points: borrower age 11, gender Androgynous, and residence at 559 Belvedere Way Northwest, Belmont (ZIP S0A). |
| Expected redaction | From: [GIVENNAME] [SURNAME]<br>Key data points: borrower age [AGE], gender [GENDER], and residence at [BUILDINGNUM] [STREET], [CITY] (ZIP [ZIPCODE]). |
| V2 prediction | From: [GIVENNAME] [SURNAME]<br>Key data points: borrower age [AGE], gender [GENDER], and residence at [BUILDINGNUM] [STREET], [CITY] (ZIP [ZIPCODE]). |

The model treated the multi-part given name as one entity and separated the building number, street, city and postal code correctly.

#### Record 17 · 11 of 12 entities matched, city missed

The complete sentence containing the error appears below. The preceding review summary and following finance sentence are omitted. All nine annotations outside this sentence matched.

| Version | Contact and residency details |
|---|---|
| Original input | Action items include updating the client profile with current contact info (+6237992-3353) and confirming residency details for Perdue (J0A). |
| Expected redaction | Action items include updating the client profile with current contact info ([TELEPHONENUM]) and confirming residency details for [CITY] ([ZIPCODE]). |
| V2 prediction | Action items include updating the client profile with current contact info ([TELEPHONENUM]) and confirming residency details for **Perdue** ([ZIPCODE]). |

The model removed the phone number and postal code but left the full city name visible. No prediction overlapped the six characters at offsets `[409, 415)`.

[Evaluation and error analysis](docs/evaluation.md) covers partial redactions, label errors, an email baseline and a formatting experiment. [Reproduce the measurements](docs/evaluation.md#reproduce-the-results).

## Ethical considerations and limitations

A missed location combined with a date could identify someone in a shared report. Training and evaluation used synthetic English records. Unfamiliar names, languages and document layouts may have different error rates, so relying on automatic redaction alone could expose some groups more often than others. Check both versions before release. The model can miss names and identifiers or remove useful text. It does not inspect text inside images or vector artwork. Scanned PDFs and DOCX are unsupported. [Privacy and document limitations](docs/evaluation.md#limits-and-responsible-use).

## Author

**Shane Fernando** developed this project independently at the University of Toronto for CSC413. Work included dataset preparation, model training and evaluation, the inference and document pipelines, the API, the web interface and automated testing.
