# TechDocs Quality & Governance Gatekeeper

BITS PCAM ZG516 Assignment 2, Part B.

## Setup

```bash
pip install -r requirements.txt
ollama serve
ollama pull qwen2.5:7b-instruct
```

## Run Evaluation

```bash
python -m eval.evaluate --model qwen2.5:7b-instruct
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

## Local Models

Supported model tags include `qwen2.5:7b-instruct`, `deepseek-r1:7b`, and `gpt-oss-20b`. The evaluator aliases `qwen2.5-7b` and `qwen2.5:7b` to `qwen2.5:7b-instruct`, and aliases `deepseek-r1-7b` to `deepseek-r1:7b`.
