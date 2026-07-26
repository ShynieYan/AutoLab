from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


EvidenceStatus = Literal[
    "measured",
    "estimated",
    "unsupported",
    "target_device_validation_required",
    "evidence_insufficient",
    "not_comparable",
]


class DeliveryModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EntityReference(DeliveryModel):
    entity_type: Literal[
        "dataset", "plan", "compile", "run", "evaluation", "agent_round",
        "model_artifact", "export", "deployment_validation", "intelligence", "report", "code_preview",
    ]
    entity_id: str
    revision: Optional[str] = None
    content_sha256: Optional[str] = None


class EvidenceReference(DeliveryModel):
    source: EntityReference
    field: Optional[str] = None
    value: Any = None


class LineageEdge(DeliveryModel):
    edge_id: str
    source: EntityReference
    target: EntityReference
    relation_type: Literal[
        "derived_from", "confirmed_as", "compiled_to", "executed_as",
        "evaluated_by", "reproduces", "exported_as", "validated_by",
        "analyzed_by", "reported_as", "previewed_as",
    ]
    created_at: datetime
    evidence_source: Optional[str] = None


class LineageGraph(DeliveryModel):
    schema_version: Literal["1.0"] = "1.0"
    root: EntityReference
    entities: list[EntityReference] = Field(default_factory=list)
    edges: list[LineageEdge] = Field(default_factory=list)
    unresolved: list[EntityReference] = Field(default_factory=list)


class ReproducibilityEvidence(DeliveryModel):
    status: EvidenceStatus
    value: Optional[str] = None
    source: Optional[str] = None
    limitation: Optional[str] = None


class ReproductionPreflight(DeliveryModel):
    schema_version: Literal["1.0"] = "1.0"
    source_run_id: str
    checked_at: datetime
    overall_status: Literal["ready", "confirmation_required", "blocked", "evidence_insufficient"]
    checks: dict[str, ReproducibilityEvidence] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)


class ModelPackageFile(DeliveryModel):
    path: str
    size_bytes: int = Field(ge=0)
    sha256: str


class FeatureSchemaItem(DeliveryModel):
    name: str
    dtype: str
    required: bool = True


class ModelPackageManifest(DeliveryModel):
    schema_version: Literal["1.0"] = "1.0"
    package_id: str
    created_at: datetime
    source_run_id: str
    source_plan_id: Optional[str] = None
    source_dataset_sha256: Optional[str] = None
    model_id: str
    model_name: Optional[str] = None
    model_format: Literal["python_pickle"] = "python_pickle"
    features: list[FeatureSchemaItem]
    target_name: str
    label_mapping: dict[str, Any] = Field(default_factory=dict)
    best_params: dict[str, Any] = Field(default_factory=dict)
    metric_summary: dict[str, Optional[float]] = Field(default_factory=dict)
    metric: Optional[str] = None
    score: Optional[float] = None
    preprocessing_summary: dict[str, Any] = Field(default_factory=dict)
    validation_strategy: Optional[str] = None
    model_file_checksum: Optional[str] = None
    package_checksum: Optional[str] = None
    generator_version: str = "p1.8"
    runtime_environment: dict[str, str] = Field(default_factory=dict)
    files: list[ModelPackageFile] = Field(default_factory=list)
    load_validation_status: Literal["pending", "passed", "failed"] = "pending"
    limitations: list[str] = Field(default_factory=list)


class MeasurementEvidence(DeliveryModel):
    status: EvidenceStatus
    value: Optional[float] = None
    unit: Optional[str] = None
    method: Optional[str] = None
    assumptions: list[str] = Field(default_factory=list)


class HostInferenceBenchmark(DeliveryModel):
    status: Literal["measured", "unsupported"]
    batch_size: int = Field(default=1, ge=1)
    warmup_runs: int = Field(default=0, ge=0)
    repetitions: int = Field(default=0, ge=0)
    latency_ms_p50: Optional[float] = None
    latency_ms_p95: Optional[float] = None
    latency_ms_p99: Optional[float] = None
    throughput_per_second: Optional[float] = None
    host_environment: dict[str, str] = Field(default_factory=dict)


class DeploymentValidationArtifact(DeliveryModel):
    schema_version: Literal["1.0"] = "1.0"
    artifact_id: str
    created_at: datetime
    export_id: str
    flash: MeasurementEvidence
    host_inference: HostInferenceBenchmark
    ram: MeasurementEvidence
    target_device: MeasurementEvidence
    package_load_valid: bool
    input_schema_valid: bool
    output_valid: bool
    limitations: list[str] = Field(default_factory=list)


class ComparabilityAssessment(DeliveryModel):
    schema_version: Literal["1.0"] = "1.0"
    run_a: str
    run_b: str
    status: Literal["comparable", "not_comparable", "evidence_insufficient"]
    checks: dict[str, bool] = Field(default_factory=dict)
    reasons: list[str] = Field(default_factory=list)


class IntelligenceStatement(DeliveryModel):
    statement_id: str
    kind: Literal["observation", "inference", "recommendation"]
    code: str
    message: str
    severity: Literal["info", "warning", "critical"] = "info"
    evidence: list[EvidenceReference] = Field(default_factory=list)
    auto_execute: Literal[False] = False


class ExperimentIntelligenceReport(DeliveryModel):
    schema_version: Literal["1.0"] = "1.0"
    report_id: str
    created_at: datetime
    rule_set_version: str
    source_run_id: str
    baseline_run_id: Optional[str] = None
    comparability: Optional[ComparabilityAssessment] = None
    statements: list[IntelligenceStatement] = Field(default_factory=list)
    deployment_readiness: Optional[EvidenceStatus] = None
    limitations: list[str] = Field(default_factory=list)


class AlgorithmReportManifest(DeliveryModel):
    schema_version: Literal["1.0"] = "1.0"
    report_id: str
    run_id: str
    source_entities: list[EntityReference] = Field(default_factory=list)
    generated_at: datetime
    generated_by: Literal["rule", "llm_draft"] = "rule"
    report_format: Literal["html", "markdown", "json"]
    content_sections: dict[str, Any] = Field(default_factory=dict)
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    llm_usage: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    checksum: str
    file_path: str
    file_size_bytes: int = 0


class DeploymentCodePreview(DeliveryModel):
    schema_version: Literal["1.0"] = "1.0"
    preview_id: str
    export_id: str
    package_id: str
    run_id: str
    generated_at: datetime
    target_language: Literal["python", "c-interface", "both"]
    preview_type: Literal["deployment_code_preview"] = "deployment_code_preview"
    files: list[ModelPackageFile] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    source_manifest_checksum: str
    generator_version: str = "p2-alpha-1"
