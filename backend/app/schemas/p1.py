from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.automl.config_schema import ExperimentRunResult
from app.schemas.p0 import ColumnSummary


ExperimentControlMode = Literal["ai_auto", "hybrid", "expert"]
ConstraintSource = Literal["user", "planner", "default"]
MetricDirection = Literal["maximize", "minimize"]
WarningSeverity = Literal["info", "warning", "critical"]
RoundStatus = Literal["queued", "running", "completed", "failed", "skipped"]


class P1SchemaModel(BaseModel):
    """Strict base class for versioned P1 data contracts."""

    model_config = ConfigDict(extra="forbid")


class FieldConstraint(P1SchemaModel):
    source: ConstraintSource = "default"
    locked: bool = False


class ExperimentControl(P1SchemaModel):
    mode: ExperimentControlMode = "hybrid"
    optimization_enabled: bool = False
    metric_constraint: FieldConstraint = Field(default_factory=FieldConstraint)
    validation_constraint: FieldConstraint = Field(default_factory=FieldConstraint)
    model_constraint: FieldConstraint = Field(default_factory=FieldConstraint)
    search_constraint: FieldConstraint = Field(default_factory=FieldConstraint)


class ClassDistributionItem(P1SchemaModel):
    label: str
    count: int = Field(ge=0)
    ratio: float = Field(ge=0.0, le=1.0)


class TargetProfile(P1SchemaModel):
    column: str
    dtype: str
    unique_count: int = Field(ge=0)
    class_distribution: list[ClassDistributionItem] = Field(default_factory=list)
    imbalance_ratio: Optional[float] = Field(default=None, ge=0.0)


class DatasetSummaryV1(P1SchemaModel):
    schema_version: Literal["1.0"] = "1.0"
    dataset_id: str
    filename: str
    source_path: Optional[str] = None
    file_size_bytes: Optional[int] = Field(default=None, ge=0)
    format: str
    rows: int = Field(ge=0)
    columns: int = Field(ge=0)
    feature_count: Optional[int] = Field(default=None, ge=0)
    missing_rate: float = Field(ge=0.0, le=1.0)
    target_profile: Optional[TargetProfile] = None
    group_columns: list[str] = Field(default_factory=list)
    column_summaries: list[ColumnSummary] = Field(default_factory=list)


class PlannerMetadata(P1SchemaModel):
    mode: ExperimentControlMode
    source: Literal["rule_based", "llm"]
    fallback_used: bool = False
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class RecommendationReason(P1SchemaModel):
    code: str
    message: str


class AnalysisWarning(P1SchemaModel):
    code: str
    severity: WarningSeverity
    message: str


class AnalysisReport(P1SchemaModel):
    schema_version: Literal["1.0"] = "1.0"
    experiment_id: str
    run_id: str
    round_id: int = Field(ge=1)
    best_model: Optional[str] = None
    primary_metric: str
    metric_direction: MetricDirection
    score: Optional[float] = None
    recommendation: Literal[
        "save_model",
        "accept_with_warning",
        "optimize",
        "review_risk",
        "no_valid_model",
    ]
    reasons: list[RecommendationReason] = Field(default_factory=list)
    warnings: list[AnalysisWarning] = Field(default_factory=list)
    summary: str

    @model_validator(mode="after")
    def validate_recommendation_state(self) -> "AnalysisReport":
        has_valid_model = self.best_model is not None and self.score is not None
        if self.recommendation == "no_valid_model" and has_valid_model:
            raise ValueError("no_valid_model cannot include both best_model and score")
        if self.recommendation != "no_valid_model" and not has_valid_model:
            raise ValueError("a valid recommendation requires best_model and score")
        return self


OptimizationActionName = Literal[
    "expand_search_space",
    "increase_cv",
    "reduce_model_complexity",
    "increase_model_candidates",
    "remove_large_models",
]


class OptimizationAction(P1SchemaModel):
    action: OptimizationActionName
    reason_code: str
    priority: Literal["low", "medium", "high"]
    parameters: dict[str, Any] = Field(default_factory=dict)


class OptimizationSuggestion(P1SchemaModel):
    schema_version: Literal["1.0"] = "1.0"
    experiment_id: str
    source_round_id: int = Field(ge=1)
    should_continue: bool = False
    actions: list[OptimizationAction] = Field(default_factory=list)
    summary: str

    @model_validator(mode="after")
    def validate_continuation_actions(self) -> "OptimizationSuggestion":
        if self.should_continue and not self.actions:
            raise ValueError("should_continue requires at least one optimization action")
        return self


class RoundStage(P1SchemaModel):
    name: Literal["planner", "engine", "analyzer", "optimization"]
    status: RoundStatus
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    message: Optional[str] = None


class ExperimentRound(P1SchemaModel):
    schema_version: Literal["1.0"] = "1.0"
    round_id: int = Field(ge=1)
    trigger: Literal["initial", "optimization"]
    status: RoundStatus
    stages: list[RoundStage] = Field(default_factory=list)
    result: Optional[ExperimentRunResult] = None
    analysis: Optional[AnalysisReport] = None
    optimization: Optional[OptimizationSuggestion] = None
