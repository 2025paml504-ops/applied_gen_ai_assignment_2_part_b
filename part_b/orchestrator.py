"""Lightweight orchestration for the TechDocs governance prompt workflow."""

from __future__ import annotations

import concurrent.futures
from typing import Any, Dict, Protocol


class PromptClient(Protocol):
    def generate_with_repair(self, prompt: Any, payload: dict[str, Any]) -> dict[str, Any]: ...


class TechDocsOrchestrator:
    """Runs P1, independent P2/P3 stages, evidence merge, and conditional P4."""

    def __init__(self, registry: Any, client: PromptClient) -> None:
        self.registry = registry
        self.client = client

    def _normalize_repo_docs(self, raw_repo_docs: Dict[str, str]) -> Dict[str, str]:
        normalized = {str(key).strip(): str(value).strip() for key, value in raw_repo_docs.items()}
        return {
            key: value
            for key, value in normalized.items()
            if key and value
        }

    def run_pipeline(self, raw_repo_docs: Dict[str, str]) -> Dict[str, Any]:
        """Execute P1, parallel P2/P3, aggregation, and conditional P4 remediation."""
        docs = self._normalize_repo_docs(raw_repo_docs)

        audit_input = {
            "service_name": docs.get("service_name", "unknown-service"),
            "service_tier": docs.get("service_tier", "T3"),
            "repository_url": docs.get("repository_url", "https://unknown.invalid/repository"),
            "documentation": docs.get("documentation") or "\n".join(f"{k}: {v}" for k, v in docs.items()),
        }
        audit_res = self._execute_stage("techdocs_audit", "2.1.0", audit_input)

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            future_p2 = executor.submit(
                self._execute_stage,
                "runbook_triage",
                "1.4.0",
                {
                    "service_name": audit_input["service_name"],
                    "service_tier": audit_input["service_tier"],
                    "runbook": docs.get("runbook") or docs.get("documentation", ""),
                    "active_alert_text": docs.get("active_alert_text", "No active alert text supplied."),
                },
            )
            future_p3 = executor.submit(
                self._execute_stage,
                "architecture_contract",
                "1.3.0",
                {
                    "service_name": audit_input["service_name"],
                    "architecture_document": docs.get("architecture_document") or docs.get("documentation", ""),
                },
            )
            runbook_res = future_p2.result()
            arch_res = future_p3.result()

        aggregated_evidence = {
            "audit": audit_res,
            "runbook": runbook_res,
            "architecture": arch_res,
        }

        remediation_res: dict[str, Any] | None = None
        decision = audit_res.get("readiness_decision")
        if decision in ("fail", "review"):
            remediation_res = self._execute_stage(
                "remediation_patch",
                "1.2.0",
                {
                    "service_name": audit_input["service_name"],
                    "missing_sections": audit_res.get("missing_sections", []),
                    "audit_rationale": "\n".join(
                        finding.get("description", "")
                        for finding in audit_res.get("findings", [])
                        if isinstance(finding, dict)
                    ) or "Remediation is required by the audit readiness decision.",
                    "evidence": aggregated_evidence,
                    "docs": docs,
                },
            )

        return {
            "status": decision,
            "aggregated_evidence": aggregated_evidence,
            "remediation_patch": remediation_res,
            "passed_governance": decision == "pass",
        }

    def _execute_stage(self, prompt_id: str, version: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Resolve a prompt and delegate inference plus conditional repair to the client."""
        prompt = self.registry.get_prompt(prompt_id, version)
        result = self.client.generate_with_repair(prompt, payload)
        if not isinstance(result, dict):
            raise TypeError(f"Stage {prompt_id}@{version} returned non-dict output")
        return result
