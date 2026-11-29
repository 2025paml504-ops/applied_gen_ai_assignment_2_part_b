"""Four versioned prompt specifications for the TechDocs governance gate."""

from __future__ import annotations

from .base import PromptSpec, VersionedRegistry
from ..schemas.models import (
    ArchitectureContractInput,
    ArchitectureContractOutput,
    RemediationPatchInput,
    RemediationPatchOutput,
    RunbookTriageInput,
    RunbookTriageOutput,
    TechDocsAuditOutput,
    TechDocsReadinessAuditInput,
)


def _json_instruction(output_schema: type) -> str:
    return (
        "Return exactly one valid JSON object and no Markdown fences. "
        "Match every field and enum of this Pydantic v2 JSON Schema:\n"
        f"{output_schema.model_json_schema()}"
    )


AUDIT_RUBRIC = """
TECHDOCS READINESS RUBRIC
Score 90-100: complete overview, explicit ownership, reproducible setup, stable API contract, architecture, runbook, observability, security, deployment and recovery data. Evidence is current and executable.
Score 75-89: only minor gaps; no ambiguous ownership or missing critical recovery/operability information.
Score 60-74: several important sections exist, but one or more critical Tier 0/1 areas lack executable detail.
Score 40-59: documentation is useful but materially incomplete for a production gate.
Score 0-39: overview or ownership is absent, setup/runbook is unusable, or operational evidence is unsafe to trust.

Miss a section only when the supplied text has no substantive evidence. Overview means purpose and customer impact. Ownership means a team, Slack channel or resolvable on-call alias. Local setup means commands and prerequisites. API contract means interface and validation behavior. Architecture means trust boundaries and dependencies. Runbook means alert response and escalation. Observability means dashboards, metrics and traces. Security means auth and secrets. Deployment means release/rollback mechanism. Disaster recovery means RPO/RTO or tested restore.

Remediation actions must be imperative, ordered from production risk to low risk, and contain verifiable acceptance criteria. Never invent evidence that is not in the document. For Tier 0/1, missing runbook, ownership or rollback evidence reduces the score more heavily. For Tier 2/3, onboarding, API and deployment gaps dominate.

CALIBRATED EXAMPLE A: A payments README states purpose, owner, Docker setup, Stripe settlement API, Kafka event flow, dashboards and deployment. It omits secrets and rollback. Expect readiness around 78, missing SECURITY and DISASTER_RECOVERY or DEPLOYMENT depending explicit evidence. Example rationale: major operational controls exist but recovery detail is incomplete.
CALIBRATED EXAMPLE B: One paragraph says “payments service handles transactions.” No owner or commands. Expect readiness below 25 and missing a broad set of sections, including OVERVIEW only if not present, plus OWNERSHIP, LOCAL_SETUP, API_CONTRACT, RUNBOOK, OBSERVABILITY and DISASTER_RECOVERY.
CALIBRATED EXAMPLE C: A Tier 3 batch cataloger has complete schedule, owner, replay procedure and run logging but omits local setup. Score around 70-80 and flag LOCAL_SETUP and maybe SECURITY if secrets are undocumented.

GOVERNANCE NOTE: Section scores must be internally consistent with the overall readiness score. Missing critical sections should be represented in both the missing_sections list and the corresponding section_scores where the evaluator requires field-level telemetry. Actions must identify an owner, a verification command or review evidence, and a practical completion condition.
"""

TRIAGE_RUBRIC = """
RUNBOOK TRIAGE RUBRIC
SEV_1_CRITICAL: customer transactions, search availability, booking, fraud, payment, check-in or global control plane is down or at substantial immediate loss risk; or rollback can safely prevent continuing loss.
SEV_2_HIGH: isolated degradation, elevated latency/error, a recoverable pipeline lag or a bounded customer subset, without evidence of imminent outage-wide loss.

Extract concrete alerts, symptoms and alert rule names rather than paraphrasing as generic statements. Include thresholds if present. Rollback exists only when an executable command or a clearly copyable sequence is supplied. “Rollback button” alone is not a command. Triage score 90-100 means severity, commands, dashboard, rollback, ownership and escalation are complete. 75-89 means safe triage with minor ambiguity. 60-74 means partial triage requiring operator judgment. Below 60 means missing sequencing or executable recovery evidence.

On-call actions must start from immediate containment, preserve evidence, identify impact, execute verified rollback/failover, confirm business metrics, communicate, and assign follow-up. Do not expose credentials or destructive commands beyond the supplied runbook. For pagination lag, inspect consumer lag and checkpoint status before replay. For payment failures, stop writes if the documented runbook authorizes it and protect idempotency.

CALIBRATED EXAMPLE A: Alert text “checkout p95 > 1500ms for 5m; error budget burn 20x; 18% payment declines” with a documented `kubectl rollout undo deployment/checkout-api -n production`. Severity SEV_1_CRITICAL if booking/payment loss is active. Rollback true, score 85-95.
CALIBRATED EXAMPLE B: Hotel inventory consumer lag reaches 25 minutes during a regional partition, no writes are corrupted and replay command is documented. Severity SEV_2_HIGH, with consumer restart and replay as bounded actions.
CALIBRATED EXAMPLE C: Generic alert “database is unhealthy” with no name, threshold, owner, rollback or dashboard. Alert severity may be SEV_2_HIGH if no immediate loss, triage score 35-50, and rollback false.

ROLLBACK BOUNDARY: Abort an active canary before full image revert. Revert only a documented revision after abort failure, and verify database compatibility plus health before declaring recovery. Never infer image tags or reverse migrations; stop writes and escalate schema recovery. Rollback exists only with an executable, environment-specific command.

ON-CALL EXAMPLE 1: Checkout p95 2800ms and decline 19%. Run `kubectl rollout undo deployment/checkout-api -n production`; JSON has SEV_1_CRITICAL, rollback true, score 92, and actions: abort canary, verify metrics, page Payments, then Ledger.

ON-CALL EXAMPLE 2: Hotel lag 31 minutes without oversell. Replay `bin/replay-inventory --since 60m --dry-run=false`; JSON has SEV_2_HIGH, rollback true, score 88, and actions: stabilize consumer, replay bounded lag, compare room counts, escalate Kafka ownership if replay fails.
"""

ARCH_RUBRIC = """
ARCHITECTURE CONTRACT RUBRIC
Map only dependencies named explicitly or directly supported by strong protocol clues in the supplied text. Protocol enum: GRPC for RPC/gRPC, KAFKA for event streams, REST_HTTPS for HTTP APIs/webhooks, GRAPHQL for GraphQL.
Availability SLO must retain syntax like 99.95%; do not fabricate 99.99% if the source says 99.9%. Use 99.0% only when source explicitly states 99.0%; never infer missing precision. Each upstream dependency needs name, protocol, criticality 1-5 and availability_slo. Criticality 5 means an outage blocks primary journeys; 1 means optional or background optimization.

SPOF risks include a single region, shared broker partition, sole database primary, lone gateway, shared credential provider, or missing multi-zone failover. State the failure impact and mitigating control if one exists. Contract score 90-100 for complete topology, protocols, SLOs, flows and recovery. 75-89 has strong mapping with modest omissions. 60-74 has topology but weak SLO or SPOF detail. Below 60 is ambiguous or materially incomplete.

CALIBRATED EXAMPLE A: Flight search calls airline inventory over REST/HTTPS (99.95%), consumes fare-change Kafka events (99.9%), and depends on Redis cache (99.9). Criticalities: 5, 4 and 3. Flag sole Redis cluster as a SPOF if no replicas/region failover are described.
CALIBRATED EXAMPLE B: Loyalty points architecture says Kafka and PostgreSQL but gives no SLO, protocol detail or downstream list. Return known dependencies, conservative SLO text only if it can be supported, and a score below 60.
CALIBRATED EXAMPLE C: Backstage plugin uses the catalog GraphQL API and plugin service REST/HTTPS APIs. No database is claimed. Do not invent PostgreSQL or Redis.

CONTRACT BOUNDARY CHECK: Include a protocol only once per documented interface; list its evidence location in data_flows or rationale. Separate upstream targets from downstream consumers. If no SLO percentage is documented, leave availability_slo empty rather than copying a platform-wide default. Mark a component as critical only when losing it blocks the primary travel journey. For every SPOF, identify the failed component, affected user journey, and an explicit mitigation or state that no mitigation is documented. Keep protocol values exact and do not infer a database or cache dependency from a service name.
"""

PATCH_RUBRIC = """
REMEDATION PATCH RUBRIC
Generate a copy-paste Markdown patch suitable for a pull request. Organize only requested missing sections using clear headings, operationally accurate placeholders and no invented service facts. The Markdown may be a patch block such as ```markdown ... ```, but the field itself must remain a string.

Map each missing section: OVERVIEW purpose/user journey; OWNERSHIP team and on-call channel; LOCAL_SETUP prerequisites and commands; API_CONTRACT endpoint/schema and compatibility; ARCHITECTURE context and dependencies; RUNBOOK symptoms, triage, escalation and rollback; OBSERVABILITY dashboards, metrics and alerts; SECURITY authentication, authorization and secret ownership; DEPLOYMENT pipeline and rollback; DISASTER_RECOVERY RPO/RTO and restore drill.

Conventional commit syntax is one line: docs(scope): description or fix(scope)!: description. Keep 10-100 characters in the description. PR description must summarize why, exact sections changed, verification performed or recommended, and a rollout risk note. Never claim commands, ownership or SLOs are verified unless included in the audit rationale.

CALIBRATED EXAMPLE A: Missing RUNBOOK and OBSERVABILITY for checkout. Patch has “## Runbook” and “## Observability” with placeholders for alert, command, dashboard and owner. Commit: docs(checkout-payments): add runbook and observability sections.
CALIBRATED EXAMPLE B: Missing OWNERSHIP and SECURITY for hotel inventory. Patch names no fabricated team. Commit: docs(hotel-inventory): define ownership and security controls.
CALIBRATED EXAMPLE C: Missing DISASTER_RECOVERY for a Kafka pipeline. Patch adds RPO/RTO and restore drill placeholders. Commit: docs(fare-stream): document disaster recovery procedure.

BACKSTAGE FORMATTING: Preserve the H1, owner metadata, TechDocs front matter, badges, annotations and unrelated links. Retain existing heading IDs and exact anchor tags; for `## Rollback Procedure {#rollback-procedure}`, replace content inside that scope rather than emitting a duplicate heading. Keep stable slug wording and existing link targets. Preserve Mermaid, tabs and code-block language tags outside the patch.

ROLLBACK PATCH EXAMPLE ONE:
Existing metadata and badge remain unchanged. Patch: `## Rollback Procedure {#rollback-procedure}\n1. Abort the canary.\n2. Run documented stable-release promotion or `kubectl rollout undo deployment/checkout-api -n production`.\n3. Verify rollout status and payment decline p95.\n4. Escalate database reversals to ownership.`

ROLLBACK PATCH EXAMPLE TWO:
Existing `## Restore and Replay {#restore-and-replay}` remains the anchor. Patch: `## Restore and Replay {#restore-and-replay}\n- RPO: <documented>\n- RTO: <documented>\n- Restore: <approved snapshot command>\n- Replay: <approved checkpoint command>\n- Verify offsets and reconcile sample records.` Use placeholders rather than claiming restored targets or a completed drill.

PATCH VERIFICATION REQUIREMENTS: Before emitting a section, state the source evidence used for each command or owner. If evidence is absent, retain a named placeholder and add a remediation note that identifies the missing proof. Preserve existing heading hierarchy and all anchor references. Commit text and PR text must describe only changed sections and may mention verification only when the supplied audit rationale confirms it. For any security or deployment patch, include a review owner and a rollback or secret-rotation review step without fabricating credentials or approvals.
"""


def _spec(name: str, version: str, description: str, rubric: str, input_schema: type, output_schema: type, examples: str, token_count: int, task_type: str, changelog: list[dict] | None = None) -> PromptSpec:
    system_prompt = (
        f"You are the TechDocs Quality & Governance Gatekeeper for {name}.\n"
        "You audit developer documentation for travel-technology microservices, Backstage plugins and data pipelines.\n"
        "Be conservative: evidence not present in the supplied document must not be invented. "
        "Prefer false negatives over unsafe positive claims.\n"
        "Output only the requested JSON object. Reject unsupported values rather than guessing.\n\n"
        + rubric
        + "\nADDITIONAL FEW-SHOT EXAMPLES\n"
        + examples
    )
    user_template = (
        "Audit the following input. Apply the rubric and return a single JSON object.\n"
        "INPUT SCHEMA:\n{input_schema}\n\nDOCUMENT INPUT:\n{user_input}\n\n"
        + _json_instruction(output_schema)
    )
    model_variants = {
        "qwen2.5:7b-instruct": {"response_format": "json_object"},
        "deepseek-r1:7b": {"strip_think_tags": True},
        "gpt-oss:20b": {"format": "json"},
    }
    return PromptSpec(
        name, version, "Sonal Gupta", description, input_schema, output_schema,
        system_prompt, user_template, token_count, task_type,
        created_at="2026-11-29",
        changelog=changelog,
        default_params={"temperature": 0.0, "max_tokens": token_count},
        model_variants=model_variants,
    )


PROMPT_REGISTRY = VersionedRegistry()
PROMPT_REGISTRY.register(_spec(
    "techdocs_audit", "2.0.0", "Baseline qualitative audit of service documentation readiness",
    "Audit the service documentation and provide qualitative readiness scoring.",
    TechDocsReadinessAuditInput, TechDocsAuditOutput,
    "Example output style: qualitative readiness JSON.",
    token_count=900,
    task_type="documentation_governance",
    changelog=[{"version": "2.0.0", "changes": ["Established baseline qualitative readiness scoring."]}],
))
PROMPT_REGISTRY.register(_spec(
    "techdocs_audit", "2.1.0", "Audits documentation completeness and production readiness",
    AUDIT_RUBRIC, TechDocsReadinessAuditInput, TechDocsAuditOutput,
    "Example output style: JSON with service_name, service_tier, overall_score, readiness_decision, missing_sections and findings. Use only pass/review/fail and T0/T1/T2/T3.",
    token_count=1180,
    task_type="documentation_governance",
    changelog=[
        {"version": "2.0.0", "changes": ["Established baseline qualitative readiness scoring."]},
        {"version": "2.1.0", "changes": ["Added calibrated scoring, schema governance, and escalation rules."]},
    ],
))
PROMPT_REGISTRY.register(_spec(
    "runbook_triage", "1.4.0", "Extracts operational alerts and executable on-call triage",
    TRIAGE_RUBRIC, RunbookTriageInput, RunbookTriageOutput,
    "Example output style: JSON with alerts, rollback_available, rollback_command and escalation_path.",
    token_count=1060,
    task_type="incident_triage",
    changelog=[{"version": "1.4.0", "changes": ["Added executable rollback and escalation triage extraction."]}],
))
PROMPT_REGISTRY.register(_spec(
    "architecture_contract", "1.3.0", "Maps dependencies, protocols, SLOs and SPOF risks",
    ARCH_RUBRIC, ArchitectureContractInput, ArchitectureContractOutput,
    "Example output style: JSON with dependencies, protocols, slo_target_percent, slo_evidence_text and single_points_of_failure.",
    token_count=1081,
    task_type="architecture_extraction",
    changelog=[{"version": "1.3.0", "changes": ["Added dependency, SLO evidence, and SPOF extraction."]}],
))
PROMPT_REGISTRY.register(_spec(
    "remediation_patch", "1.2.0", "Generates copy-paste documentation patches and PR metadata",
    PATCH_RUBRIC, RemediationPatchInput, RemediationPatchOutput,
    "Example output style: JSON with patched_sections and remediation_notes. Map section names to Markdown replacement text.",
    token_count=1020,
    task_type="documentation_remediation",
    changelog=[{"version": "1.2.0", "changes": ["Added targeted Backstage patching and remediation metadata generation."]}],
))

__all__ = ["PROMPT_REGISTRY", "PromptSpec"]
