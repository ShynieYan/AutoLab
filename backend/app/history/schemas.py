from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field
from app.agent.schemas import AgentSession
from app.delivery.schemas import ComparabilityAssessment
from app.planner.schemas import ExperimentPlan
from app.setup.schemas import ConfirmedPlan


class ExperimentHistoryItem(BaseModel):
    run_id: str
    experiment_name: str
    dataset_id: Optional[str] = None
    dataset_name: Optional[str] = None
    created_time: datetime
    status: str
    task_type: Optional[str] = None
    best_model: Optional[str] = None
    best_model_display_name: Optional[str] = None
    best_score: Optional[float] = None
    metric: Optional[str] = None
    control_mode: Optional[str] = None
    plan_id: Optional[str] = None
    plan_revision: Optional[int] = None
    artifact_available: bool = False
    optimization_insight_count: int = 0


class ExperimentHistoryResponse(BaseModel):
    items: list[ExperimentHistoryItem] = Field(default_factory=list)
    total: int
    page: int = 1
    page_size: int = 20


class TimelineItem(BaseModel):
    code: str
    label: str
    status: Literal["recorded", "unavailable"]
    occurred_at: Optional[datetime] = None
    source: Optional[str] = None


class ExperimentHistoryDetail(BaseModel):
    experiment: ExperimentHistoryItem
    timeline: list[TimelineItem]


class ExperimentDesignSnapshot(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    run_id: str
    available: bool
    read_only: Literal[True] = True
    status: str
    plan_id: Optional[str] = None
    plan_revision: Optional[int] = None
    execution_mode: Optional[Literal["single_run", "agent_optimization"]] = None
    confirmed_plan: Optional[ConfirmedPlan] = None
    experiment_plan: Optional[ExperimentPlan] = None
    agent_session: Optional[AgentSession] = None
    agent_match: Literal["exact_run", "plan_fallback", "none"] = "none"
    limitations: list[str] = Field(default_factory=list)


class ComparisonValue(BaseModel):
    field: str
    label: str
    experiment_a: Any = None
    experiment_b: Any = None
    changed: bool
    source: str


class ExperimentResultComparison(BaseModel):
    best_model_a: Optional[str] = None
    best_model_b: Optional[str] = None
    best_score_a: Optional[float] = None
    best_score_b: Optional[float] = None
    metric_a: Optional[str] = None
    metric_b: Optional[str] = None
    score_delta: Optional[float] = None
    directly_comparable: bool = False
    cv_std_a: Optional[float] = None
    cv_std_b: Optional[float] = None
    evaluation_metrics_a: dict[str, Optional[float]] = Field(default_factory=dict)
    evaluation_metrics_b: dict[str, Optional[float]] = Field(default_factory=dict)
    ranking_a: list[dict[str, Any]] = Field(default_factory=list)
    ranking_b: list[dict[str, Any]] = Field(default_factory=list)
    warning_codes_a: list[str] = Field(default_factory=list)
    warning_codes_b: list[str] = Field(default_factory=list)


class HistoryRuleInsight(BaseModel):
    code: str
    message: str
    source: Literal["Experiment History"] = "Experiment History"


class ExperimentComparisonResponse(BaseModel):
    experiment_a: ExperimentHistoryItem
    experiment_b: ExperimentHistoryItem
    design_comparison: list[ComparisonValue]
    result_comparison: ExperimentResultComparison
    insights: list[HistoryRuleInsight]
    comparability: Optional[ComparabilityAssessment] = None


class ReproducibilityManifest(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    generated_at: datetime
    run_id: str
    experiment_id: str
    status: str
    dataset_id: Optional[str] = None
    dataset_name: Optional[str] = None
    dataset_sha256: Optional[str] = None
    plan_id: Optional[str] = None
    plan_revision: Optional[int] = None
    control_mode: Optional[str] = None
    confirmed_at: Optional[datetime] = None
    experiment_plan: Optional[dict[str, Any]] = None
    field_decisions: dict[str, Any] = Field(default_factory=dict)
    compile_feedback: Optional[dict[str, Any]] = None
    result_summary: dict[str, Any] = Field(default_factory=dict)
    evaluation_artifact_models: list[str] = Field(default_factory=list)
    runtime_environment: dict[str, str] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    evidence_status: Literal["complete", "evidence_insufficient"] = "evidence_insufficient"
    confirmed_plan_sha256: Optional[str] = None
    compiled_yaml_sha256: Optional[str] = None
    random_seed: Optional[int] = None
    split_fingerprint: Optional[str] = None
    split_fingerprint_kind: Optional[Literal["definition", "indices"]] = None
    model_capability_snapshot: dict[str, Any] = Field(default_factory=dict)
    reproduction_of_run_id: Optional[str] = None


class ReproductionCheck(BaseModel):
    field: str
    status: Literal["match", "changed", "evidence_insufficient"]
    expected: Any = None
    actual: Any = None
    message: str


class ReproductionPreflightResponse(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    source_run_id: str
    overall_status: Literal["ready", "confirmation_required", "blocked", "evidence_insufficient"]
    checks: list[ReproductionCheck] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ReproductionComparisonResponse(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    source_run_id: str
    candidate_run_id: str
    configuration_match: bool
    checks: list[ReproductionCheck] = Field(default_factory=list)
    result_comparison: ExperimentResultComparison


class HistoricalDraftResponse(BaseModel):
    source_run_id: str
    source_plan_id: str
    dataset: Any
    review: Any
    preview: Any
