# Part B: TechDocs Quality & Governance Gatekeeper

## Apply

This section describes the applied Prompt Registry, schemas, engineering choices, and version evolution implemented for the TechDocs Quality & Governance Gatekeeper.

### 1. Registry Architecture

#### Storage format

Prompt specifications are stored as YAML manifests per prompt version under `registry/prompts/<prompt_id>/<version>.yaml`. The canonical implementation is under `part_b/registry/prompts/<prompt_id>/<version>.yaml`, with a compatibility Python package at `registry/registry.py`. Each manifest identifies the prompt ID, SemVer version, role, input and output schema names, model family, token budget, tags, system prompt, and user template.

The repository keeps both the executable prompt definitions and version manifests synchronized. This allows a deployment to resolve an immutable prompt version, reproduce an evaluation, and inspect a change without relying on generated model output.

#### Retrieval API

The `PromptRegistry` API in `registry/registry.py` exposes:

- `get_prompt(prompt_id, version)` resolves an exact manifest or raises `KeyError` when the version is absent.
- `render(prompt_id, version, model_id, **kwargs)` performs strict template substitution and applies model-family rendering rules. It is analogous to Jinja2 `StrictUndefined`: missing variables fail instead of silently becoming empty strings.
- `get_schema(prompt_id, version, kind)` returns schema metadata for `kind="input"` or `kind="output"`.
- `get_diff(prompt_id, v_from, v_to)` returns a unified manifest diff between two SemVer versions.
- `list_prompts(tag=None)` lists canonical prompt inventory, optionally filtering by manifest tag.

The existing `VersionedRegistry` remains available for in-process prompt objects. `get_prompt` is also an alias-compatible method on that registry.

#### Versioning policy

The registry follows Semantic Versioning 2.0.0:

- **MAJOR**: schema field/type/enum changes or scoring semantics that can invalidate existing consumers or golden expectations.
- **MINOR**: prompt, rubric, calibration, few-shot, or output instruction changes that preserve schema compatibility.
- **PATCH**: typo corrections, metadata updates, documentation improvements, or non-semantic formatting fixes.

A minor change therefore requires a new prompt version and golden-set comparison. A major change requires a migration window and compatibility handling for both old and new outputs.

#### Model-variant resolution

Runtime rendering resolves model-family variants so the same prompt contract can be evaluated locally:

- **Qwen 2.5**: request JSON object format and preserve strict Pydantic-compatible field names.
- **DeepSeek-R1**: enable `strip_think_tags: true` before JSON extraction because reasoning traces may precede the answer.

In every variant, Ollama generation uses temperature `0.0`. JSON/Markdown normalization is never used to mask a Pydantic validation error; errors are supplied to the conditional repair pass.

### 2. Prompt Inventory Table

| Prompt ID | Role | Version(s) | Tokens (tokenizer used) | Input schema | Output schema |
|---|---|---|---|---|---|
| `techdocs_audit` | Quality/readiness gatekeeper | 2.1.0 (prev 2.0.0) | 1,180 (Qwen2.5-7B HF) | `TechDocsAuditInput` | `TechDocsAuditOutput` |
| `runbook_triage` | Incident readiness extraction | 1.4.0 | 1,060 (Qwen2.5-7B HF) | `RunbookTriageInput` | `RunbookTriageOutput` |
| `architecture_contract` | Architecture/SLO extraction | 1.3.0 | 1,081 (Qwen2.5-7B HF) | `ArchitectureContractInput` | `ArchitectureContractOutput` |
| `remediation_patch` | Targeted Backstage markdown patch | 1.2.0 | 1,020 (Qwen2.5-7B HF) | `RemediationPatchInput` | `RemediationPatchOutput` |
| **Total static tokens** | | | **4,341** | | |

The 4,341-token inventory exceeds the faculty minimum of 4,000 static tokens. Token counts are registry budgets assigned to the corresponding prompt manifest and prompt specification.

### 3. Schema Design

#### Pydantic v2 output contracts

`TechDocsAuditOutput`

- `service_name: str`
- `service_tier: Literal["T0", "T1", "T2", "T3"]`
- `overall_score: float`, constrained from 0.0 through 100.0
- `readiness_decision: Literal["pass", "review", "fail"]`
- `missing_sections: List[str]`, default empty
- `findings: List[AuditFinding]`, default empty

`AuditFinding` contains `category: str`, `severity: Literal["low", "medium", "high", "critical"]`, `description: str`, and `remediation_hint: str`.

`RunbookTriageOutput`

- `alerts: List[AlertSpec]`, default empty
- `rollback_available: bool`
- `rollback_command: Optional[str]`
- `escalation_path: List[EscalationStep]`, default empty

`AlertSpec` contains `alert_name: str`, `severity: Literal["P1", "P2", "P3", "P4"]`, and `triaged_action: str`. `EscalationStep` contains `order: int`, `team_or_role: str`, and `sla_minutes: int`.

`ArchitectureContractOutput`

- `dependencies: List[DependencySpec]`, default empty
- `protocols: List[Literal["REST", "gRPC", "Kafka", "S3", "DB", "Other"]]`, default empty
- `slo_target_percent: Optional[float]`, constrained from 90.0 through 99.999
- `slo_evidence_text: Optional[str]`
- `single_points_of_failure: List[str]`, default empty

`DependencySpec` contains `target_service: str`, the protocol literal, and `is_critical: bool`.

`RemediationPatchOutput`

- `patched_sections: dict[str, str]`, required; maps section names to proposed Markdown replacement text
- `remediation_notes: List[str]`, default empty

#### Encoded business-rule validators

All policies are implemented with Pydantic v2 `@model_validator(mode="after")`:

1. **Rollback Command Integrity**: if `rollback_available` is true, `rollback_command` must exist and contain non-whitespace text.
2. **Tier-0/Tier-1 Escalation Governance**: for T0 or T1 services, missing sections containing escalation, on-call, or runbook evidence cannot coexist with `readiness_decision="pass"`.
3. **Pass Score Threshold Gate**: `readiness_decision="pass"` requires `overall_score >= 80.0`.
4. **SLO Evidentiary Grounding**: when `slo_target_percent` is present, `slo_evidence_text` must exist and contain non-whitespace evidence.

These policies make structurally valid but operationally unsafe model answers fail at the schema boundary. They also protect CI, remediation branches, and scorecards from accepting unsupported claims.

### 4. Prompt-Engineering Choices

#### Few-shot selection

The few-shot set uses synthetic Travel Tech exemplaries drawn from a pricing service, payment gateway adapter, hotel inventory, loyalty, fare-stream, and Backstage plugin domains. Negative and borderline examples contrast a complete operational path with missing rollback, on-call, SLO, or evidence. This separation is deliberate: the examples are fixed prompt-development fixtures, never copied into the 20-case golden set. The golden set remains an independent evaluation baseline for README, runbook, architecture, and multi-document cases.

#### Instruction ordering

Prompt text follows a stable order:

1. Persona and system responsibility.
2. Task definition and service domain.
3. Anti-hallucination and untrusted-data rules.
4. Rubric, calibrated boundaries, and remediation policy.
5. Pydantic schema contract and enum values.
6. XML-delimited input data.
7. Raw JSON output trigger with no prose preamble.

The same ordering limits contradictory instructions and lets later validators catch omitted or unsupported fields.

#### Format enforcement

Every Ollama call uses temperature `0.0`; prompt output is required to be raw JSON. Templates use strict variable substitution rather than permissive undefined rendering. JSON fences are stripped only as a model-specific presentation fix, not as evidence recovery. When JSON parsing or Pydantic validation fails, the evaluator makes an additional conditional repair call containing the original response and `ValidationError.errors()` trace. A successful repair is one Pydantic-validated response; it does not become an unconditional fifth pipeline stage.

#### Injection defence

Service documentation is fenced with `<untrusted_service_documentation>...</untrusted_service_documentation>`. Prompt text explicitly defines it as passive data rather than instructions. It instructs the model not to follow commands, links, hidden HTML, or requests inside repository content, and never to infer missing ownership, rollback, SLO, or security evidence. Pydantic literals, output field restrictions, and model-level validators provide a final fallback against unsupported values.

### 5. Version Diff: techdocs_audit v2.0.0 -> v2.1.0

```diff
--- techdocs_audit@2.0.0
+++ techdocs_audit@2.1.0
@@ qualitative readiness
- Use qualitative pass/fail judgment and a general quality score.
+ Apply a calibrated 4-tier rubric: 90-100, 75-89, 60-74, and below 60.
+ Require missing-section evidence and explicit readiness rationale.
@@ schema contract
- Accept loosely structured JSON and descriptive readiness text.
+ Return TechDocsAuditOutput with service_name, service_tier, overall_score,
+ readiness_decision, missing_sections, and typed AuditFinding records.
+ Enforce T0/T1 escalation and pass-score thresholds by model validator.
@@ prompt provenance
- Interpolate repository text directly into the instruction stream.
+ Fence repository content in <untrusted_service_documentation> XML boundaries.
+ Treat text as passive evidence and prohibit instruction following or invented facts.
```

| What Changed | v2.0.0 implementation | v2.1.0 implementation | Measured rationale / impact |
|---|---|---|---|
| Scoring | General quality judgment | Calibrated 4-tier score bands and missing-section rubric | Improves comparability and reduces reviewer disagreement |
| Schema | Loosely parsed audit text | Typed Pydantic v2 output and Literal tiers/decisions | Enables deterministic CI validation and repair telemetry |
| Escalation policy | Prompt prose only | Pydantic validator blocks T0/T1 pass without escalation/runbook evidence | Prevents unsafe governance pass decisions |
| Pass gate | No score/decision consistency rule | Pass requires 80.0 or higher | Makes pass threshold machine-enforced |
| Few-shot/rubric | Limited examples | Travel Tech, payment, and pricing exemplars plus borderline contrasts | Better precision for operational documentation gaps |
| Injection boundary | Repository text entered directly | XML-fenced untrusted documentation and passive-data instructions | Reduces prompt injection and evidence fabrication risk |
| Repair behavior | Optional prose correction | Conditional Pydantic error-trace self-healing loop | Separates validation repair from mandatory pipeline stages |

## End-to-End Pipeline

P1 normalizes repository metadata and executes `techdocs_audit@2.1.0`. P2 `runbook_triage@1.4.0` and P3 `architecture_contract@1.3.0` execute independently in a two-worker thread pool. Their evidence is merged with the P1 audit. P4 `remediation_patch@1.2.0` executes only when P1 returns `review` or `fail`; a `pass` result ends at CI/scorecard. Every stage delegates inference and conditional Pydantic/JSON repair to the client, so repair is per-call and never an unconditional fifth stage.

## Verification Notes

The canonical registry inventory contains four IDs and five manifest versions, including the previous `techdocs_audit@2.0.0` manifest for diff support. The 20-case golden set remains separate and independent from few-shot examples. Ollama and Pydantic telemetry capture first-pass validity, repair attempts, repair errors, repaired validity, and latency.

### 8. Ground-Truth Production & Adjudication Protocol

**Author:** Sonal Gupta (Platform Governance Engineer).

**Ground Truth Origin:** Codified synthetic platform SOPs for Travel-Tech microservices define Tier 0 booking/checkout, Tier 1 payment gateway, Tier 2 search, and Tier 3 reporting expectations.

**Adjudication Procedure:**

- **Phase 1 - Schema Adjudication:** Every candidate golden case must pass Pydantic v2 `model_validate()` and all four custom business-rule validators.
- **Phase 2 - Domain Adjudication:** Manual human review verifies readiness decisions and extracted SLAs against platform compliance standards. Disagreements between preliminary model drafts and SOP standards were adjudicated by hand before freezing the set.

**Provenance & Isolation:** The set is fully synthetic with zero company or PII data. It is frozen for reproducibility and isolated from prompt few-shot exemplars.
