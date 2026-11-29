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

At least four cases are tagged adversarial or edge-case. The synchronized cases 4, 5, 14, and 15 carry `adversarial: true` and `difficulty: "edge_case"`.

## 3. AI Assistant Declaration

GitHub Copilot was used as a code-assistant for implementation, test generation, documentation, and repository verification. Local Ollama models perform inference without sending the synthetic cases to a proprietary hosted API. The resulting code and data remain under local repository control.
