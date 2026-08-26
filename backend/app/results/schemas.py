from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field
from app.automl.config_schema import ExperimentRunResult
from app.evaluation.schemas import ConfusionMatrixArtifact, EvaluationArtifact, ModelComparisonSummary, PredictionCoverage
from app.run.schemas import RunStatus
from app.schemas.p1 import AnalysisReport

class RunSummaryInfo(BaseModel):
    run_id: str
    experiment_id: str
    status: RunStatus
    error: Optional[str] = None
    presentation: Optional["ResultPresentationContext"] = None


class ExperimentDecisionExplanation(BaseModel):
    field: str
    label: str
    value: Any = None
    display_value: Optional[str] = None
    source: Literal["user", "planner", "default"]
    locked: bool
    reason: str


class ExperimentSourceSummary(BaseModel):
    plan_id: str
    revision: int
    control_mode: Literal["ai_auto", "hybrid", "expert"]
    confirmed_at: datetime
    dataset_id: str
    task_type: str
    target: str
    group: Optional[str] = None
    metric: str
    validation: str
    models: list[str] = Field(default_factory=list)
    search_budget: str
    decisions: list[ExperimentDecisionExplanation] = Field(default_factory=list)


class ResultPresentationContext(BaseModel):
    """Backend-owned display facts for Results.

    Fields are optional so historical P0.5 runs remain readable.  The frontend
    must display ``missing_fields`` instead of reconstructing facts from local
    workflow state.
    """

    experiment_name: Optional[str] = None
    dataset_id: Optional[str] = None
    dataset_name: Optional[str] = None
    task_type: Optional[str] = None
    target: Optional[str] = None
    group: Optional[str] = None
    metric: Optional[str] = None
    validation: Optional[str] = None
    model_ids: list[str] = Field(default_factory=list)
    search_budget: Optional[str] = None
    resource_constraints: dict[str, Any] = Field(default_factory=dict)
    plan_available: bool = False
    source: Literal["confirmed_plan", "experiment_plan", "run_metadata", "legacy_result"]
    missing_fields: list[str] = Field(default_factory=list)


class EvaluationModelSummary(BaseModel):
    model_id: str
    available: bool
    detail_level: Literal["light", "full", "unavailable"]
    task_type: Optional[str] = None
    scalar_metrics: dict[str, Optional[float]] = Field(default_factory=dict)
    prediction_coverage: Optional[PredictionCoverage] = None
    warning_codes: list[str] = Field(default_factory=list)
    confusion_matrix: Optional[ConfusionMatrixArtifact] = None
    confusion_matrix_available_in_detail: bool = False


class EvaluationSummary(BaseModel):
    available: bool
    best_model_id: Optional[str] = None
    models: list[EvaluationModelSummary] = Field(default_factory=list)
    generation_failure_count: int = 0
    store_failure_count: int = 0
    unavailable_reason: Optional[str] = None


class EvaluationArtifactResponse(BaseModel):
    available: bool
    run_id: str
    model_id: str
    reason: Optional[str] = None
    artifact: Optional[EvaluationArtifact] = None

class ExperimentSummaryResponse(BaseModel):
    run: RunSummaryInfo
    result: ExperimentRunResult
    analysis: AnalysisReport
    evaluation_summary: Optional[EvaluationSummary] = None
    experiment_source: Optional[ExperimentSourceSummary] = None
    model_display_names: dict[str, str] = Field(default_factory=dict)
    model_comparison: Optional[ModelComparisonSummary] = None
