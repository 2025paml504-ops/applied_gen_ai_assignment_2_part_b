# TechDocs Quality & Governance Gatekeeper

BITS PCAM ZG516 Assignment 2, Part B.

## Setup

```bash
pip install -r requirements.txt
ollama serve
ollama pull qwen2.5:7b-instruct
ollama pull deepseek-r1:7b
ollama pull gpt-oss:20b
```

The mandatory GPT-OSS model uses the rubric/config alias `gpt-oss-20b`. If an Ollama build exposes it as `gpt-oss:20b`, pull that Ollama tag; the runner accepts both `gpt-oss-20b` and `gpt-oss:20b` and normalizes them for evaluation. GPT-OSS must be evaluated as one of the three submission models.


## Run Evaluation — Mandatory Submission Triad

```bash
python -m eval.evaluate --model qwen2.5:7b-instruct
python -m eval.evaluate --model deepseek-r1:7b
python -m eval.evaluate --model gpt-oss-20b
```

## Verification

```bash
python token_count.py && pytest -v
```

## Package Layout

- `registry/prompts/`: YAML prompt manifests by prompt ID and SemVer version.
- `registry/registry.py`: prompt retrieval, rendering, schema lookup, diff, and inventory APIs.
- `schemas/models.py`: Pydantic v2 output contracts and after-model governance validators.
- `data/golden_set.jsonl`: 20 synthetic Travel Tech cases.
- `data/DATA_STATEMENT.md`: synthetic-data, distribution, PII, and AI-assistant declaration.
- `eval/evaluate.py`: Ollama evaluation CLI.
- `eval/metrics.py`: validity, repair, success, P50, and P95 metrics.
- `eval/results/`: generated CSV and JSON evaluation outputs.
- `models/config.yaml`: Qwen, DeepSeek-R1, and gpt-oss runtime settings.
- `docs/part_b_report.md`: complete faculty report and Apply section.

## Model Tiering

### Mandatory Submission Triad

1. Qwen 2.5-7B-Instruct
2. DeepSeek-R1-7B
3. GPT-OSS 20B

## Local Models

| Family | Ollama pull/tag | Runtime behavior |
|---|---|---|
| Qwen 2.5 | `qwen2.5:7b-instruct` | `json` response format, temperature `0.0` |
| DeepSeek-R1 | `deepseek-r1:7b` | Strip reasoning `<think>` tags, temperature `0.0` |
| GPT-OSS | `gpt-oss:20b` (config alias `gpt-oss-20b`) | `json` response format, temperature `0.0` |

The evaluator aliases `qwen2.5-7b` and `qwen2.5:7b` to `qwen2.5:7b-instruct`, and aliases `deepseek-r1-7b` to `deepseek-r1:7b`. Model-specific names and runtime options are documented in `models/config.yaml`.
