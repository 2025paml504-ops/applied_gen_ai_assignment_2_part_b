"""Strict Pydantic v2 schemas for the four TechDocs governance prompts."""

from enum import Enum
from typing import List

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, conint, constr, model_validator


Score = conint(ge=0, le=100)
ShortText = constr(strip_whitespace=True, min_length=1, max_length=500)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ServiceTier(str, Enum):
    TIER_0_CRITICAL = "TIER_0_CRITICAL"
    TIER_1_CUSTOMER = "TIER_1_CUSTOMER"
    TIER_2_SUPPORT = "TIER_2_SUPPORT"
    TIER_3_BATCH = "TIER_3_BATCH"


class ReadinessLevel(str, Enum):
    READY = "READY"
    CONDITIONALLY_READY = "CONDITIONALLY_READY"
    NOT_READY = "NOT_READY"


class MissingSectionType(str, Enum):
    OVERVIEW = "OVERVIEW"
    OWNERSHIP = "OWNERSHIP"
    LOCAL_SETUP = "LOCAL_SETUP"
    API_CONTRACT = "API_CONTRACT"
    ARCHITECTURE = "ARCHITECTURE"
    RUNBOOK = "RUNBOOK"
    OBSERVABILITY = "OBSERVABILITY"
    SECURITY = "SECURITY"
    DEPLOYMENT = "DEPLOYMENT"
    DISASTER_RECOVERY = "DISASTER_RECOVERY"


class Severity(str, Enum):
    SEV_1_CRITICAL = "SEV_1_CRITICAL"
    SEV_2_HIGH = "SEV_2_HIGH"


class Protocol(str, Enum):
    GRPC = "GRPC"
    KAFKA = "KAFKA"
    REST_HTTPS = "REST_HTTPS"
    GRAPHQL = "GRAPHQL"


class TechDocsReadinessAuditInput(StrictModel):
    service_name: constr(strip_whitespace=True, min_length=2, max_length=100)
    service_tier: Literal["T0", "T1", "T2", "T3"]
    repository_url: constr(strip_whitespace=True, min_length=8, max_length=300)
    documentation: constr(strip_whitespace=True, min_length=20)


class RunbookTriageInput(StrictModel):
    service_name: constr(strip_whitespace=True, min_length=2, max_length=100)
    service_tier: Literal["T0", "T1", "T2", "T3"]
    runbook: constr(strip_whitespace=True, min_length=20)
    active_alert_text: constr(strip_whitespace=True, min_length=5, max_length=3000)


class Dependency(StrictModel):
    name: constr(strip_whitespace=True, min_length=2, max_length=100)
    protocol: Protocol
    criticality: conint(ge=1, le=5)
    availability_slo: constr(pattern=r"^99(?:\.\d{1,3})?%$", max_length=20)


class ArchitectureContractInput(StrictModel):
    service_name: constr(strip_whitespace=True, min_length=2, max_length=100)
    architecture_document: constr(strip_whitespace=True, min_length=20)


class RemediationPatchInput(StrictModel):
    service_name: constr(strip_whitespace=True, min_length=2, max_length=100)
    missing_sections: List[MissingSectionType]
    audit_rationale: constr(strip_whitespace=True, min_length=20, max_length=3000)


class AuditFinding(BaseModel):
    category: str
    severity: Literal["low", "medium", "high", "critical"]
    description: str
    remediation_hint: str


class TechDocsAuditOutput(BaseModel):
    service_name: str
    service_tier: Literal["T0", "T1", "T2", "T3"]
    overall_score: float = Field(ge=0.0, le=100.0)
    readiness_decision: Literal["pass", "review", "fail"]
    missing_sections: List[str] = Field(default_factory=list)
    findings: List[AuditFinding] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_audit_rules(self) -> "TechDocsAuditOutput":
        if self.service_tier in ("T0", "T1"):
            missing_lower = [section.lower() for section in self.missing_sections]
            if any(term in missing_lower for term in ("escalation", "on-call", "runbook")):
                if self.readiness_decision == "pass":
                    raise ValueError(
                        f"Tier {self.service_tier} services cannot 'pass' without on-call/escalation sections."
                    )
        if self.readiness_decision == "pass" and self.overall_score < 80.0:
            raise ValueError(
                f"Readiness decision 'pass' requires overall_score >= 80.0, got {self.overall_score}."
            )
        return self


class AlertSpec(BaseModel):
    alert_name: str
    severity: Literal["P1", "P2", "P3", "P4"]
    triaged_action: str


class EscalationStep(BaseModel):
    order: int
    team_or_role: str
    sla_minutes: int


class RunbookTriageOutput(BaseModel):
    alerts: List[AlertSpec] = Field(default_factory=list)
    rollback_available: bool
    rollback_command: Optional[str] = None
    escalation_path: List[EscalationStep] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_rollback_rule(self) -> "RunbookTriageOutput":
        if self.rollback_available and (not self.rollback_command or not self.rollback_command.strip()):
            raise ValueError("rollback_available is True, but rollback_command is empty or missing.")
        return self


class DependencySpec(BaseModel):
    target_service: str
    protocol: Literal["REST", "gRPC", "Kafka", "S3", "DB", "Other"]
    is_critical: bool


class ArchitectureContractOutput(BaseModel):
    dependencies: List[DependencySpec] = Field(default_factory=list)
    protocols: List[Literal["REST", "gRPC", "Kafka", "S3", "DB", "Other"]] = Field(default_factory=list)
    slo_target_percent: Optional[float] = Field(default=None, ge=90.0, le=99.999)
    slo_evidence_text: Optional[str] = None
    single_points_of_failure: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_slo_evidence_rule(self) -> "ArchitectureContractOutput":
        if self.slo_target_percent is not None and (
            not self.slo_evidence_text or not self.slo_evidence_text.strip()
        ):
            raise ValueError("slo_target_percent is declared, but slo_evidence_text is empty or missing.")
        return self


class RemediationPatchOutput(BaseModel):
    patched_sections: dict[str, str] = Field(
        ..., description="Map of section_name to proposed markdown replacement"
    )
    remediation_notes: List[str] = Field(default_factory=list)


# Faculty-facing input schema aliases used by the registry inventory.
TechDocsAuditInput = TechDocsReadinessAuditInput
RunbookTriageInputSchema = RunbookTriageInput
ArchitectureContractInputSchema = ArchitectureContractInput
RemediationPatchInputSchema = RemediationPatchInput
