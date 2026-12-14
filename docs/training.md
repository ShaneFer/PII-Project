# From annotated text to a redaction model

[Project](../README.md) · [Evaluation](evaluation.md) · [Installation](../INSTALL.md)

The experiment asks how well continued fine-tuning detects PII in synthetic English text and which mistakes leave characters exposed. The pilot and continued runs share the same architecture and tag set. We use the application decoder for the final comparison so both models face the same character-level task.

## Data and preprocessing

[Exploratory analysis](../CSC413_PII_Data_Exploration.ipynb) examined category frequencies, token lengths and annotation validity. Its sampling experiments are separate from the final splits below.

| Run | Source | Train | Validation | Test |
|---|---|---:|---:|---:|
| [Pilot v1](../PII_Training_v1.ipynb) | [Ai4Privacy Mini](https://huggingface.co/datasets/ai4privacy/openpii-masking-mini-10k) | 975 | 173 | 108 |
| [Continued v2](../PII_Training_v2.ipynb) | [Ai4Privacy OpenPII](https://huggingface.co/datasets/ai4privacy/pii-masking-openpii-1m) | 20,000 | 1,000 | 1,500 |

*Table 1. English examples in each training run. The head-to-head comparison uses the same 1,500 v2 test records for both checkpoints.*

The pilot reserved 15% of English training rows for validation using seed 42 and used the publisher's English validation rows as a small test set. V2 used the following procedure, recorded in the [split manifest](../experiments/v2/split_manifest.json).

1. Pin the full and Mini revisions. Exclude the normalized text of all 1,256 English rows from the pinned Mini snapshot. When available, the notebook also excludes a historical pilot export.
2. Stream the full training partition with a 10,000-example shuffle buffer and seed 42. Keep 20,000 unique English examples. Verify spans, labels and supplied annotation values. Retain rows with empty annotation lists.
3. Draw 2,500 additional English rows from the publisher's validation partition with seed 43. Shuffle these with seed 44 and split them into 1,000 validation and 1,500 test records.
4. Reject repeated normalized text across all partitions. The deduplication key uses Unicode NFKC, case folding and collapsed whitespace. The tokenizer receives the original string so the character offsets stay valid.

The [verified split statistics](../experiments/v2/split_audit.json) show 162,550 training annotations, 7,860 validation annotations and 12,335 test annotations. All three splits cover 19 categories. Median lengths were 330, 319.5 and 337.5 Unicode code points, respectively. Test records average 8.22 annotations and range from 53 to 1,200 code points. [Test category counts](evaluation.md#category-results) range from 237 SEX annotations to 1,505 GIVENNAME annotations.

The original pilot did not pin a dataset revision. The Mini exclusion reduces direct overlap risk, but the exact historical snapshot cannot be guaranteed. A [separate overlap audit](evaluation.md#split-overlap) checks whether replacing entity values reveals similar wording across v2 splits.

## Forward pass

![Model architecture from WordPiece offsets to reconstructed spans](figures/model.svg)

*Figure 1. Solid arrows carry model inputs and predictions. The dashed path preserves original character offsets for decoding.*

The fast uncased WordPiece tokenizer produces token IDs, attention masks and offsets. During training, sequences are truncated to 512 tokens including special tokens. The data collator pads within a batch. Each fully enclosed token receives a beginning (B) or continuation (I) label for its entity. Tokens outside annotations receive O. Special tokens, padding, ambiguous overlaps and tokens that straddle annotation boundaries are ignored in the cross-entropy loss using label `-100`.

For a batch of B sequences of length L, the embedding and encoder output has shape B × L × 768. Each of six blocks applies 12-head self-attention followed by a feed-forward transformation with GELU. Residual connections and layer normalization follow both sublayers. Dropout (0.1) precedes the linear classifier. The classifier produces B × L × 39 logits for 19 pairs of B/I tags and one O tag.

| Learned component | Calculation | Parameters |
|---|---|---:|
| Embeddings | (30,522 vocabulary + 512 positions) × 768 + 2 × 768 for normalization | 23,835,648 |
| Encoder | 6 × 7,087,872 for attention, feed-forward layers and normalization | 42,527,232 |
| Classifier | 768 × 39 weights + 39 biases | 29,991 |
| **Total** | **Sum of checkpoint tensors** | **66,392,871** |

*Table 2. Parameter counts from the recorded v2 checkpoint. Each block includes four 768 × 768 attention projections, two projections between 768 and 3,072 dimensions, their biases and two layer normalizations.*

At [inference](../pii_redaction/inference.py), each window shares 128 tokens with the next. The decoder selects the highest-probability label per token, preferring the window with the most context on both sides for repeated offsets. It reconstructs BIO spans once across all windows. An orphan I starts a new span. Spans never join across non-whitespace gaps. The lowest token probability within a span becomes its score. These scores are uncalibrated.

## Training and checkpoint selection

| Setting | Pilot | Continued run |
|---|---|---|
| Initialization | `distilbert-base-uncased` and a new classification head | Saved v1 weights, head, tokenizer and label mapping |
| Learning rate | 0.00002 | 0.00001 |
| Epochs | 3 | 2 additional |
| Batch size × accumulation steps | 8 × 1 | 8 × 2 |
| Weight decay | 0.01 | 0.01 |
| Warmup | Trainer default | 6% of steps |
| Seed | 42 | 42 |
| Selection | Best validation BIO F1 | Best validation BIO F1 |

*Table 3. Settings taken from the training notebooks and [v2 experiment record](../experiments/v2/experiment.json).*

V2 used AdamW, a linear schedule and FP16 on a Tesla T4. The smaller learning rate limits update size when continuing from trained weights. Accumulation doubles the effective batch to 16 while keeping eight examples in memory per forward pass. These were configuration choices. The saved runs document checkpoint selection, with no controlled hyperparameter sweep.

![Training loss drops from 0.1702 to 0.0435. Validation markers are at steps 1,250 and 2,500.](figures/training-loss.svg)

*Figure 2. The [recovered Trainer history](../experiments/v2/training_history.json) records loss every 100 optimizer steps. The orange markers are the only two validation measurements. Regenerate with `python scripts/plot_training.py`.*

| Epoch | Step | Validation loss | Precision | Recall | Strict BIO F1 |
|---|---:|---:|---:|---:|---:|
| 1 | 1,250 | 0.04604 | 91.38% | 91.88% | 91.63% |
| 2 | 2,500 | 0.04140 | 92.18% | 92.68% | **92.43%** |

*Table 4. The second checkpoint had the higher validation F1. Two validation observations cannot establish how additional epochs would behave.*

## Reproduce training

1. Use a Colab runtime with access to the source datasets. Run [v1](../PII_Training_v1.ipynb) in order. Copy the complete exported `pii-distilbert-final` folder contents to `MyDrive/CSC413/PII_Model_Pilot/model/`. For an exact comparison use the [recorded pilot checkpoint](../experiments/v2/v1_sha256.json) if available.
2. Run [v2](../PII_Training_v2.ipynb) on a T4 with Drive mounted. The install cell pins the training libraries. Confirm the pilot mapping and dataset revisions. Keep the split files and manifest together. The notebook checks saved split hashes on reuse.
3. Select the checkpoint on validation F1. The notebook requires an explicit release for the final BIO test. Keep the test data out of subsequent selection decisions. Export the ZIP containing the model and test set. Keep it outside version control.
4. Use the [installer](../INSTALL.md#2-choose-a-checkpoint) for the recorded export. For newly trained weights set `PII_MODEL_DIR` to the new folder and pass the same directory to the evaluator. Save new results separately. [Compare the checkpoints](evaluation.md#reproduce-the-results) using a common test file.

The [experiment record](../experiments/v2/experiment.json) contains the original Python, Torch, Transformers, Datasets and Accelerate versions. The [history extract](../experiments/v2/training_history.json) retains steps, epochs, learning rates, training losses and validation measurements from `checkpoint-2500/trainer_state.json` for run `20261205T065225Z-cf0d25d8`. It excludes private storage paths and optimizer state.
