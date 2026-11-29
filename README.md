# applied_gen_ai_assignment_2_part_b
Automated TechDocs quality and governance audit engine with versioned prompt registry, strict Pydantic schemas, and self-healing JSON repair loops powered by local open-weight LLMs (Qwen 2.5 / Llama 3.1 via Ollama).


# 🛠️ TechDocs Governance Gatekeeper
### Automated Documentation Quality, Production Readiness & Compliance Engine
**Course:** PCAM ZG516 — Applied Generative AI (Assignment 2, Part B)  
**Author:** Sonal Gupta  
**Domain:** Developer Productivity & Platform Engineering (Travel Tech)

---

## 📦 Part B Package

The complete enterprise Prompt Registry and Ollama evaluation pipeline is available under [`part_b/`](part_b/README.md). It includes four versioned Pydantic-bound prompt specifications, a 20-case travel-tech golden set, strict two-pass validation and repair recovery metrics.

## 📌 Project Overview

In high-scale microservice architectures, stale, incomplete, or unmaintained documentation directly degrades developer velocity, slows team onboarding, and creates severe production blindspots during incident triage. 

**TechDocs Governance Gatekeeper** is an automated quality assessment and remediation pipeline that audits repository documentation (`README.md`, architecture specs, and Backstage `catalog-info.yaml` TechDocs). Using local, open-weight Large Language Models (Qwen 2.5 / Llama 3.1 via Ollama), it evaluates documentation against enterprise production-readiness standards and generates deterministic, structured governance audits.

### Key Highlights
- **100% Open-Weights & Local Execution:** Powered strictly by local models (`qwen2.5:7b` / `llama3.1:8b`) via Ollama—ensuring zero proprietary API dependency and full compliance with academic guidelines.
- **Strict Pydantic Type Enforcement:** Employs strongly-typed Pydantic schemas (`TechDocsGovernanceAudit`) with constrained enums for missing section detection, numerical scoring boundaries, and prioritized remediation actions.
- **Versioned Prompt Registry:** Formally tests and tracks 3 evolutionary prompt iterations:
  - `v1_zero_shot`: Baseline unstructured JSON extraction.
  - `v2_few_shot_rubric`: Grounded with calibrated few-shot examples and scoring boundaries.
  - `v3_constrained_schema`: System-level JSON schema constraints with contextual error injection.
- **Automated Validation & Repair Telemetry:** Separately captures and measures **first-pass validation success** versus **after-repair success** using an automated traceback feedback loop.

---

## 🏛️ Business Problem & Domain Grounding

Drawn from developer productivity experience in travel tech and internal developer platforms (IDP/Backstage):
- **Onboarding Velocity:** New engineers spend excessive hours resolving undocumented local setup steps and missing architectural context.
- **Operational Reliability:** Outages escalate when service runbooks lack alert triage instructions, escalation trees, and SLO/SLA definitions.
- **Continuous Compliance:** Manual documentation reviews fail to scale across hundreds of microservices; this engine provides automated PR-level or CI/CD gatekeeping.




[ Raw Repo Docs ] ──> [ Versioned Prompt ] ──> [ Local LLM (Ollama) ] ──> [ Raw JSON Output ]
 (README/Runbook)        (v1 / v2 / v3)           (Qwen 2.5 / Llama 3)                 │
                                                                                       ▼
                                                                           [ Pydantic Validator ]
                                                                           TechDocsGovernanceAudit
                                                                               │            │
                                                                 Passed (1st Pass)    Validation Error
                                                                       │                    │
                                                                       ▼                    ▼
                                                            [ Structured Audit ]   [ Self-Healing Loop ]
                                                            • Readiness Score       Feed traceback + schema
                                                            • Missing Sections      to LLM for 2nd Pass
                                                            • Remediation Plan              │
                                                                                            ▼
                                                                                   [ Repaired Audit ]



