# Data Statement

## 1. Synthetic Data Statement

All golden cases are synthetic Travel Tech examples for checkout payments, flight search, hotel inventory, loyalty points, Kafka pipelines, fare streaming, and Backstage plugins. The repository contains no real employee, customer, booking, payment, credential, or corporate incident data.

Data is generated solely for educational evaluation. It must not be used to infer real individuals or organizations. The evaluation retains PII at zero: no PII fields are collected, no identity is reconstructed, and no external telemetry or proprietary customer export is required.

## 2. Case Distribution

The `data/golden_set.jsonl` file contains exactly 20 JSON Lines cases:

- 5 README / readiness cases
- 5 runbook / incident triage cases
- 5 architecture contract cases
- 5 multi-document / remediation cases

At least four cases are tagged adversarial or edge-case. The synchronized cases `audit-04`, `audit-05`, `arch-04`, and `arch-05` use `category: "adversarial"` or `category: "edge"` and `difficulty: "hard"`.

## Ground-Truth Production & Adjudication Protocol

### 1. Authorship and Source
* **Author / Domain Expert:** Sonal Gupta (Platform Governance & TechDocs Lead).
* **Domain Context:** Synthetic Travel-Tech microservice ecosystem (booking engines, payment adapters, search indices, and partner reporting).
* **Reference Standards:** Platform Golden Path specifications, standard SRE operational runbook checklists, and service-tier classification guidelines (Tier 0: mission-critical financial transactions; Tier 1: payment flows; Tier 2: core search/browse; Tier 3: internal telemetry/batch reporting).

### 2. Ground-Truth Production Methodology
1. **Rule-First Definition:** Scoring rubrics, missing section criteria, and required alert escalations were established prior to authoring golden inputs. A heading containing placeholder text or a TODO was explicitly codified as "missing".
2. **Drafting and Synthesis:** Service documentation scenarios were synthetically generated and reviewed. Input cases deliberately span complete, incomplete, ambiguous, and adversarial inputs.
3. **Pydantic Contract Adherence:** Every golden case contains a typed `expected_output` payload crafted to conform to the prompt's Pydantic v2 output schema.

### 3. Human and Schema Adjudication Procedure
* **Phase 1 (Automated Schema Adjudication):** All candidate ground-truth payloads are validated against `models.py` via `OutputModel.model_validate()`. Payloads triggering Pydantic constraint failures or violating any of the four business-rule validators (`@model_validator`) were rejected.
* **Phase 2 (Manual Expert Adjudication):** Ground-truth readiness decisions (`pass`, `review`, `fail`) and extracted SLO numbers were manually cross-checked against platform service tier rules. Ambiguities (such as whether an unlisted protocol maps to `Other` or `REST`) were resolved by the domain expert and codified in the prompt instructions before freezing the dataset.
* **Dataset Freezing:** The 20-case golden set is version-controlled, immutable during model evaluation runs, and strictly isolated from all few-shot prompt exemplars.


## 4. AI Assistant Declaration

GitHub Copilot was used as a code-assistant for implementation, test generation, documentation, and repository verification. Local Ollama models perform inference without sending the synthetic cases to a proprietary hosted API. The resulting code and data remain under local repository control.
