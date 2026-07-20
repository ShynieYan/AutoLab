from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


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


class HistoricalDraftResponse(BaseModel):
    source_run_id: str
    source_plan_id: str
    dataset: Any
    review: Any
    preview: Any
