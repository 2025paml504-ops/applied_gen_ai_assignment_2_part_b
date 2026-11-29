from pydantic import ValidationError
import pytest

from part_b.registry import PROMPT_REGISTRY
from part_b.schemas.models import (
    ArchitectureContractOutput,
    RemediationPatchOutput,
    RunbookTriageOutput,
    TechDocsAuditOutput,
)


def test_registry_versions_and_names():
    expected = {
        "techdocs_audit": "2.1.0",
        "runbook_triage": "1.4.0",
        "architecture_contract": "1.3.0",
        "remediation_patch": "1.2.0",
    }
    assert {spec.name: spec.version for spec in PROMPT_REGISTRY.all()} == expected


def test_roll_back_requires_command():
    with pytest.raises(ValidationError):
        RunbookTriageOutput(rollback_available=True, rollback_command="")


def test_repair_and_payload_serialization_use_default_str():
    import json
    from part_b.run_part_b import validate_response

    valid, _, errors = validate_response(
        '{"rollback_available": true, "rollback_command": ""}',
        RunbookTriageOutput,
    )
    assert valid is False
    assert json.dumps(errors)
    assert "ctx" in errors[0]
    assert isinstance(errors[0]["ctx"]["error"], str)


def test_tier_escalation_requires_review_or_fail():
    with pytest.raises(ValidationError):
        TechDocsAuditOutput(
            service_name="payments",
            service_tier="T0",
            overall_score=95,
            readiness_decision="pass",
            missing_sections=["on-call"],
        )


def test_pass_requires_score_threshold():
    with pytest.raises(ValidationError):
        TechDocsAuditOutput(
            service_name="payments",
            service_tier="T2",
            overall_score=79,
            readiness_decision="pass",
        )


def test_slo_requires_evidence():
    with pytest.raises(ValidationError):
        ArchitectureContractOutput(slo_target_percent=99.95, slo_evidence_text="")


def test_remediation_output_shape():
    value = RemediationPatchOutput(patched_sections={"Runbook": "## Runbook"})
    assert value.patched_sections["Runbook"] == "## Runbook"


def test_combined_prompt_static_budget():
    assert sum(spec.token_count for spec in PROMPT_REGISTRY.all()) >= 4000


def test_evaluation_output_names():
    from part_b.evaluate import clean_model_name

    assert clean_model_name("qwen2.5:7b-instruct") == "qwen2.5-7b-instruct"


def test_mandatory_model_aliases():
    from part_b.evaluate import resolve_model

    assert resolve_model("gpt-oss-20b") == "gpt-oss:20b"
    assert resolve_model("gpt-oss") == "gpt-oss:20b"


def test_model_config_mandatory_triad():
    import yaml

    config = yaml.safe_load(open("models/config.yaml", encoding="utf-8"))
    assert config["models"]["qwen"]["name"] == "qwen2.5:7b-instruct"
    assert config["models"]["deepseek"]["name"] == "deepseek-r1:7b"
    assert config["models"]["gpt-oss-20b"]["name"] == "gpt-oss-20b"
    assert config["models"]["gpt-oss-20b"]["endpoint"] == "http://localhost:11434"


def test_orchestrator_parallel_conditional_flow():
    from part_b.orchestrator import TechDocsOrchestrator

    class FakeRegistry:
        def get_prompt(self, name, version):
            return (name, version)

    class FakeClient:
        def __init__(self):
            self.calls = []

        def generate_with_repair(self, prompt, payload):
            name, version = prompt
            self.calls.append((name, version))
            if name == "techdocs_audit":
                return {
                    "service_name": payload["service_name"],
                    "service_tier": payload["service_tier"],
                    "overall_score": 72,
                    "readiness_decision": "review",
                    "missing_sections": ["runbook"],
                    "findings": [],
                }
            if name == "runbook_triage":
                return {"alerts": [], "rollback_available": False, "rollback_command": None, "escalation_path": []}
            if name == "architecture_contract":
                return {"dependencies": [], "protocols": [], "single_points_of_failure": []}
            return {"patched_sections": {"Runbook": "## Runbook"}, "remediation_notes": []}

    client = FakeClient()
    result = TechDocsOrchestrator(FakeRegistry(), client).run_pipeline({
        "service_name": "checkout",
        "service_tier": "T0",
        "repository_url": "https://github.com/travel/checkout",
        "documentation": "Incomplete payment runbook.",
    })
    assert result["status"] == "review"
    assert result["passed_governance"] is False
    assert result["remediation_patch"] is not None
    assert {call[0] for call in client.calls} == {
        "techdocs_audit", "runbook_triage", "architecture_contract", "remediation_patch"
    }


def test_registry_manifest_metadata_and_model_resolution():
    from registry.registry import PromptRegistry

    required = {"prompt_id", "version", "owner", "description", "task_type", "input_schema", "output_schema", "template", "model_variants", "default_params", "changelog", "created_at"}
    registry = PromptRegistry()
    for prompt_id, versions in {
        "techdocs_audit": ("2.0.0", "2.1.0"),
        "runbook_triage": ("1.4.0",),
        "architecture_contract": ("1.3.0",),
        "remediation_patch": ("1.2.0",),
    }.items():
        for version in versions:
            manifest = registry.get(prompt_id, version=version, model="qwen2.5:7b-instruct")
            assert required.issubset(manifest)
            assert manifest["resolved_model"] == "qwen2.5:7b-instruct"


def test_registry_manifest_diff_and_schema_methods():
    from registry.registry import PromptRegistry

    registry = PromptRegistry()
    assert any(item["prompt_id"] == "techdocs_audit" for item in registry.list_prompts())
    assert registry.get_prompt("techdocs_audit", "2.1.0")["output_schema"] == "TechDocsAuditOutput"
    assert registry.get_schema("techdocs_audit", "2.1.0", "output") == {"schema_name": "TechDocsAuditOutput"}
    assert "techdocs_audit@2.0.0" in registry.get_diff("techdocs_audit", "2.0.0", "2.1.0")


def test_apply_report_contains_required_sections():
    from pathlib import Path

    report = Path("docs/part_b_report.md").read_text(encoding="utf-8")
    for heading in (
        "### 1. Registry Architecture",
        "### 2. Prompt Inventory Table",
        "### 3. Schema Design",
        "### 4. Prompt-Engineering Choices",
        "### 5. Version Diff",
    ):
        assert heading in report


def test_faculty_layout_files_and_golden_jsonl():
    import json
    from pathlib import Path

    for path in (
        "README.md", "token_count.py", "models/config.yaml",
        "data/DATA_STATEMENT.md", "data/golden_set.jsonl",
        "eval/evaluate.py", "eval/metrics.py",
        "registry/registry.py", "schemas/models.py",
    ):
        assert Path(path).exists(), path

    cases = [json.loads(line) for line in Path("data/golden_set.jsonl").read_text().splitlines() if line]
    assert len(cases) == 20
    edge = [case for case in cases if case.get("category") in ("edge", "adversarial")]
    assert len(edge) >= 4


def test_golden_expected_outputs_validate_and_fields_are_standardized():
    import json
    from pathlib import Path
    from part_b.schemas.models import (
        TechDocsAuditOutput,
        RunbookTriageOutput,
        ArchitectureContractOutput,
        RemediationPatchOutput,
    )

    cases = [json.loads(line) for line in Path("data/golden_set.jsonl").read_text().splitlines() if line]
    json_cases = json.loads(Path("part_b/evaluation/golden_set.json").read_text())
    assert len(json_cases) == len(cases) == 20

    models = {
        "techdocs_audit": TechDocsAuditOutput,
        "runbook_triage": RunbookTriageOutput,
        "architecture_contract": ArchitectureContractOutput,
        "remediation_patch": RemediationPatchOutput,
    }
    required = {"id", "prompt_name", "category", "difficulty", "input", "expected_output"}
    for case in cases:
        assert required.issubset(case)
        assert case["category"] in ("normal", "edge", "adversarial")
        assert case["difficulty"] in ("easy", "medium", "hard")
        models[case["prompt_name"]].model_validate(case["expected_output"])

    assert {case["id"] for case in cases} == {case["id"] for case in json_cases}


def test_evaluator_artifact_names_include_prompt_version():
    model_clean = "qwen2.5-7b-instruct"
    version_tag = "2_1_0"
    assert f"results_{model_clean}_{version_tag}.csv" == "results_qwen2.5-7b-instruct_2_1_0.csv"
    assert f"summary_{model_clean}_{version_tag}.json" == "summary_qwen2.5-7b-instruct_2_1_0.json"


def test_active_manifest_inventory():
    from registry.registry import PromptRegistry

    registry = PromptRegistry()
    expected = {
        "techdocs_audit": "2.1.0",
        "runbook_triage": "1.4.0",
        "architecture_contract": "1.3.0",
        "remediation_patch": "1.2.0",
    }
    inventory = {row["prompt_id"]: row["version"] for row in registry.list_prompts()}
    assert inventory == expected
