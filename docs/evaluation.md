# What did redaction leave behind?

[Project](../README.md) · [Data and training](training.md) · [Reproduction commands](#reproduce-the-results)

V2 covered **99.52% of annotated characters**, yet **20.67% of records** retained at least one. A single uncovered character is enough for a record to fail complete coverage. Whether those remaining characters identify a person depends on context.

## Exact detection and coverage

Both [v1](../experiments/v2/v1_comparison.json) and [v2](../experiments/v2/coverage.json) ran on the same 1,500 synthetic English test records with the application's CPU inference pipeline. In these measurements a document means one JSONL text record. The benchmark does not measure end-to-end PDF removal, OCR or real-world anonymity.

| Metric | v1 | v2 |
|---|---:|---:|
| Exact matches | 9,521 | 11,405 |
| Extra predictions | 4,755 | 1,294 |
| Unmatched gold entities | 2,814 | 930 |
| Exact precision | 66.69% | 89.81% |
| Exact recall | 77.19% | 92.46% |
| Exact micro F1 | 71.56% | 91.12% |
| Character precision | 99.02% | 99.54% |
| Sensitive-character recall | 98.28% | 99.52% |
| Fully covered entity rate | 93.13% | 97.10% |
| Complete record coverage | 58.47% | 79.33% |

*Table 1. Pooled metrics on 12,335 annotated entities. V2 had 313 more completely covered records. Continued training changed several settings simultaneously, so the comparison cannot isolate the effect of training-set size.*

The [evaluator](../pii_redaction/evaluate.py) interprets offsets as zero-based, half-open Unicode code-point intervals in the original string. It rejects duplicate texts, duplicate annotations and invalid gold offsets.

- **Exact micro F1** uses identical start, end and label triples. Pool counts across records, then compute 2TP / (2TP + FP + FN). A wrong label creates one false positive and one false negative.
- **Character recall** is the intersection of predicted and annotated positions divided by all annotated positions. V2 covered 123,512 of 124,107, leaving 595. **Character precision** uses predicted positions as the denominator. V2 selected 124,088 positions, including 576 outside annotations.
- **Fully covered entity rate** counts gold spans with every character inside the union of predictions. Adjacent predictions can cover one entity together. An internal gap still counts as partial. V2 fully covered 11,977 of 12,335.
- **Complete record coverage** requires every annotated character in a record to be covered. All 1,500 records contained annotations. V2 fully covered 1,190. On other inputs, empty gold records are excluded from this denominator, while extra predictions still affect precision. Undefined coverage ratios are JSON `null`.

A position counts once per record even when spans overlap. Label-independent coverage can reward over-redaction, including a model that removes the entire input. Interpret it alongside precision and exact matching.

## Error analysis

| Mutually exclusive outcome per gold entity | v1 | v2 |
|---|---:|---:|
| Exact boundaries and label | 9,521 | 11,405 |
| Exact boundaries, wrong label | 470 | 220 |
| Fully covered with different boundaries | 1,497 | 352 |
| Partly covered | 637 | 303 |
| No overlap with any prediction | 210 | 55 |

*Table 2. The 930 v2 exact-match failures include 572 fully covered entities and 358 with some text left over. Of the latter, 303 were partial, so inspecting only complete misses would overlook most incomplete entities.*

### Recorded predictions

The following cases are selected to illustrate error types. The [raw prediction comparison](../experiments/v2/coverage.json) stores the original offsets and labels for these one-based record numbers. The repository omits the source rows.

| Record | Expected | Observed | Interpretation |
|---|---|---|---|
| 1 | `From: [GIVENNAME] [SURNAME]` | `From: [GIVENNAME] [SURNAME]` | Both names, age, gender and four address components matched exactly. |
| 17 | `[CITY] ([ZIPCODE])` | `Perdue ([ZIPCODE])` | The model covered the postal code but left the city at [409, 415) intact. Eleven other entities matched. |
| 18 | One IDCARDNUM at [93, 103) | IDCARDNUM [93, 96), DRIVERLICENSENUM [96, 98), IDCARDNUM [98, 103) | The fragments jointly covered the identifier. The exact entity was lost. |
| 42 | IDCARDNUM [86, 96) | DRIVERLICENSENUM [86, 96) | The label changed, but the entire value was covered. |

*Table 3. The location error in record 17 leaves original text accessible. Records 18 and 42 illustrate different recognition errors with complete character coverage.*

### Category results

| Category | Gold entities | v1 F1 | v2 F1 | v2 FP | v2 FN |
|---|---:|---:|---:|---:|---:|
| DRIVERLICENSENUM | 347 | 18.17% | 71.54% | 127 | 83 |
| IDCARDNUM | 391 | 10.08% | 73.53% | 137 | 84 |
| SURNAME | 1288 | 64.49% | 77.64% | 359 | 243 |
| GIVENNAME | 1505 | 64.13% | 79.42% | 367 | 272 |
| SEX | 237 | 28.37% | 88.35% | 41 | 17 |
| GENDER | 354 | 45.45% | 91.59% | 20 | 38 |
| TAXNUM | 293 | 61.14% | 92.44% | 13 | 30 |
| TELEPHONENUM | 687 | 87.39% | 93.17% | 48 | 46 |
| SOCIALNUM | 262 | 62.68% | 93.86% | 32 | 2 |
| STREET | 618 | 60.12% | 95.25% | 33 | 26 |
| AGE | 569 | 80.98% | 96.06% | 25 | 20 |
| BUILDINGNUM | 578 | 75.94% | 96.49% | 26 | 15 |
| CITY | 839 | 87.68% | 96.71% | 25 | 30 |
| TITLE | 820 | 67.31% | 97.75% | 20 | 17 |
| EMAIL | 898 | 98.78% | 99.39% | 7 | 4 |
| ZIPCODE | 515 | 94.86% | 99.42% | 5 | 1 |
| PASSPORTNUM | 274 | 79.79% | 99.46% | 3 | 0 |
| CREDITCARDNUMBER | 366 | 91.55% | 99.73% | 1 | 1 |
| DATE | 1494 | 99.04% | 99.80% | 5 | 1 |

*Table 4. Exact-span results ordered by v2 F1. ID numbers and names remain difficult even when the overall micro score is high.*

Dates and email addresses often have recognizable punctuation. Names can be ambiguous, and multiple identifier types can share the same character patterns. These are hypotheses for the differences in Table 4. Records 18 and 42 demonstrate identifier confusion but cannot establish its cause.

The [email-only regex](../experiments/v2/email_baseline.json) matched 867 of 898 email annotations with 16 extra email detections, for **97.36% email F1**. V2 matched 894 with seven extra, for **99.39% email F1**. The regex cannot detect the other 18 categories. Its overall micro score includes all those unsupported categories as misses.

### Why the notebook reports a different F1

The [v2 Trainer metrics](../experiments/v2/test_metrics.json) and [classification report](../experiments/v2/test_report.txt) use strict IOB2 sequence evaluation on supervised tokens. They give 92.49% F1 on 12,332 token-aligned entities. Three AGE annotations in records 582 and 591 have no fully enclosed token. The alignment rule excludes those spans from token supervision. The application compares all 12,335 original character spans after decoding, including those three. Decoding and boundary differences also affect the scores. Use **91.12%** for the application comparison. The historical pilot's 77.52% BIO F1 on 108 Mini examples belongs to a different test set.

## Split overlap

The [audit](../scripts/audit_splits.py) verified all three v2 SHA-256 hashes against the [manifest](../experiments/v2/split_manifest.json). It compared validation against training, test against training, and test against validation. The [results](../experiments/v2/split_audit.json) show **zero matches in each comparison** under three checks.

1. Compare normalized strings using NFKC, case folding and collapsed whitespace.
2. Replace every annotated value with the same placeholder, regardless of category, then compare the normalized templates.
3. Split masked templates into words, punctuation and placeholders. Compare sets of consecutive five-token sequences using Jaccard similarity (intersection size divided by union size). Count each query record with at least one match at or above 0.80. All records had at least five tokens.

This threshold screens for substantial surface overlap. It can miss paraphrases, short reused phrases and similar document structure. The audit covers the frozen v2 splits only. It cannot establish independence from pretraining data or the unpinned pilot snapshot.

## Formatting experiment

The [paired diagnostic](../scripts/format_probe.py) renders eight invented contacts three ways. Each contains a given name, surname, email and phone number in the same order. Only the surrounding wording, field labels and separators vary. These records are separate from OpenPII and were evaluated with the same v2 weights.

| Input format | Exact matches | Exact F1 | Fully covered entities | Complete records |
|---|---:|---:|---:|---:|
| Sentence | 32 / 32 | 100.00% | 32 / 32 | 8 / 8 |
| Labeled lines | 29 / 32 | 90.63% | 32 / 32 | 8 / 8 |
| Pipe-separated values | 23 / 32 | 74.19% | 30 / 32 | 6 / 8 |

*Table 5. [Recorded results](../experiments/v2/format_probe.json) for three templates. The fields produced three label errors. The pipe-separated rows had seven label errors and two untouched entities.*

The diagnostic shows sensitivity to formatting for these contacts. Eight repeated contacts cannot estimate accuracy on a new population or distinguish the effect of separators from the effect of wording. A stronger follow-up would use independently authored templates, vary one formatting feature at a time and reserve fresh data for model selection and testing.

## Limits and responsible use

Imagine sharing a redacted case note with a research team. A location left beside a date or unusual occupation could identify a person even after names disappear. Unannotated clues remain invisible to every coverage metric. Over-redaction can also distort the meaning of a record. Compare both versions and restrict access to originals, previews and downloaded copies.

- The evaluation covers synthetic English text. The [overlap audit](#split-overlap) found no cross-split matches under its three checks, but similar templates below the threshold could still inflate performance. Performance across languages, naming conventions and institutions remains unmeasured.
- The application sends inputs to FastAPI. Inference runs where that service is hosted. Temporary upload storage, server logs, the clipboard and browser downloads can retain information. Clearing the interface does not guarantee erasure.
- PDF processing maps detected text to entire words. It checks the selected boxes for remaining text and scrubs metadata. Images alongside text and vector artwork can still contain personal information. Image-only pages are rejected. Complex layouts, reading order and digital signatures can change.

## Reproduce the results

Use the [installed Python environment](../INSTALL.md), activated at the repository root. For the benchmark, copy the original export's `test.jsonl` to `data/test_v2.jsonl`. Each UTF-8 JSON line requires `source_text` and a `privacy_mask` list of `start`, `end` and `label` objects. Check the [test hash](../experiments/v2/split_manifest.json) and [bundled weight hashes](../checkpoint/v2/sha256.json) before comparing results. The commands below write separate local outputs under the ignored data folder.

```powershell
python -m pii_redaction.evaluate data/test_v2.jsonl --model-dir checkpoint/v2 --examples 1 17 18 42 --output data/v2-results.json
python -m pii_redaction.evaluate data/test_v2.jsonl --model-dir models/pii-distilbert-v1 --output data/v1-results.json
python -m pii_redaction.evaluate data/test_v2.jsonl --backend regex --output data/email-results.json
```

For the optional overlap audit, use the three original JSONL files in the notebook's `PII_v2_splits_verified` directory. Run `python scripts/audit_splits.py data/train.jsonl data/validation.jsonl data/test_v2.jsonl` with the corresponding local paths. The audit refuses files with different hashes and prints only aggregate statistics.

The saved comparison used CPU inference with PyTorch 2.15.0 and Transformers 4.57.6. The recorded reports include the input and [original single-file weight hashes](../experiments/v2/model_sha256.json). New evaluations with the bundled model record hashes for its individual files. Omit `--examples` for aggregate-only results. The independent formatting diagnostic needs only v2 and regenerates `experiments/v2/format_probe.json` with `python -m scripts.format_probe`.
