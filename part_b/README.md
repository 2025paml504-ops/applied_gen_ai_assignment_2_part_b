# Part B — TechDocs Prompt Registry & Evaluation Pipeline

## Domain rationale

Travel technology services operate during a narrow margin for customer trust. Incomplete Backstage pages slow incident response: checkout engineers may not know how to reverse a payment deployment at 3 AM, flight-search on-call engineers may lack airline dependency maps, and hotel inventory operators may lack Kafka replay commands. This package treats documentation as a production control, not as prose.

The gate audits four concerns: production readiness, runbook triage, architecture contracts, and remediation patches. It is intentionally conservative: unsupported facts are not promoted into governance evidence.

## Package layout

- `registry/base.py` — immutable `PromptSpec` and exact/latest version lookup.
- `registry/prompts.py` — four calibrated, rubric-rich prompt versions bound to Pydantic schemas.
- `schemas/models.py` — strict Pydantic v2 inputs and outputs.
- `evaluation/golden_set.json` — 20 curated travel-tech cases with ground-truth expectations.
- `evaluation/metrics.py` — validity, repair recovery, success and latency metrics.
- `run_part_b.py` — Ollama benchmark with first-pass validation and self-healing repair.

## Setup

```bash
python3 -m pip install -r requirements.txt
ollama serve
ollama pull qwen2.5:7b-instruct
ollama pull deepseek-r1:7b
ollama pull llama3.1:8b
python3 -m part_b.run_part_b
```

To use an alternative Llama-family model already available in Ollama, pass it explicitly:

```bash
python3 -m part_b.run_part_b --models qwen2.5:7b-instruct gpt-oss:20b
```

The runner sends `temperature: 0`, validates both passes through Pydantic v2, and reports `P50/P95` from the first-pass or repaired end-to-end latency.

## Model selection & migration

### Production gatekeeper: Qwen 2.5 7B Instruct

Qwen 2.5 7B Instruct is the production candidate because it offers the best balance of low single-case latency, compact local deployment, and strong instruction/JSON-schema adherence in this benchmark family. It is small enough for a shared developer-platform worker while remaining capable of following a constrained enum and rejecting unsupported fields. The gate requires schema validity before a result can enter CI state, so native structured-output behavior matters more than unrestricted prose quality.

The migration policy is staged:

1. **Baseline — Llama 3.1 8B.** Establish broad-document coverage and inspect repair behavior. Keep as a fallback while schema/JSON instability is measured.
2. **Reasoning trial — DeepSeek-R1 7B.** Use for a canary batch and diagnose whether reasoning trace or latency overhead improves audit quality. Do not promote unless Final Success and field-level correctness improve consistently.
3. **Candidate — Qwen 2.5 7B Instruct.** Promote to shadow mode in pull-request checks. Block only after its repair recovery and golden-set performance meet release thresholds.
4. **Production rollout.** Route Tier 0/1 repositories first, retain the prior model for rollback, and version prompt/rubric changes independently. Canary 10% of PR audits, then increase traffic while sampling failures for human review.
5. **Ongoing migration.** Refresh the golden set every quarter or after any rubric/schema release. Add a content-accuracy metric in addition to Pydantic validity, and pin model tags plus prompt versions for reproducible reports.

## Metrics interpretation

- **First-Pass Validity** is the percentage accepted without a repair call.
- **Repair Recovery** is recovery among cases that initially failed Pydantic validation.
- **Final Success** is schema-validity after either pass.
- **P50/P95 latency** includes repair latency for cases requiring repair and excludes unavailable Ollama calls.

Pydantic validity is a necessary governance gate, not proof of domain accuracy. Golden-ground-truth review is still required for readiness levels, dependencies, severity and patch content.
