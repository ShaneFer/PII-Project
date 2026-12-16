# DistilBERT v2 for English PII detection

This is the [final model](../../docs/training.md) from the second training run, step 2,500. The classifier predicts 39 BIO labels across 19 categories. The five Safetensors files form one checkpoint. Transformers reads them directly using the index. The original 102 tensors retain their float32 values and shapes.

[SHA-256 checksums](sha256.json) cover the tokenizer, config, index and weights. The [training export manifest](../../experiments/v2/model_sha256.json) describes the earlier single-file format. The training data and optimizer state are excluded.

Shane Fernando fine-tuned [DistilBERT base uncased](https://huggingface.co/distilbert/distilbert-base-uncased) with a token classification head and packaged the resulting weights as shards. The base model uses the [Apache License 2.0](LICENSE).

Training used filtered English examples from [OpenPII Mini](https://huggingface.co/datasets/ai4privacy/openpii-masking-mini-10k) and [OpenPII 1M](https://huggingface.co/datasets/ai4privacy/pii-masking-openpii-1m) by Ai4Privacy / Ai Suisse SA under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The notebooks convert character annotations into token labels. See the [evaluation](../../docs/evaluation.md) for limitations on synthetic and real-world use.
