from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.planner.schemas import ExperimentPlan
from app.schemas.p1 import ExperimentControl


DecisionSource = Literal["user", "planner", "default"]
DecisionField = Literal[
    "target",
    "task_type",
    "group",
    "positive_class",
    "features",
    "metric",
    "validation",
    "models",
    "search_budget",
    "resource_constraints",
]
ReviewTaskType = Literal[
    "binary_classification",
    "multiclass_classification",
    "regression",
    "unknown",
]
PlanStatus = Literal["draft", "confirmed", "running", "completed", "failed", "stale", "expired"]
CapabilityStatus = Literal["supported", "adjusted", "unsupported"]


class SetupV2Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TargetDistributionItem(SetupV2Model):
    label: str
    count: int = Field(ge=0)
    ratio: float = Field(ge=0.0, le=1.0)


class DatasetFacts(SetupV2Model):
    task_type: ReviewTaskType
    task_type_label: str
    target_column: Optional[str] = None
    sample_count: int = Field(ge=0)
    feature_count: int = Field(ge=0)
    missing_rate: float = Field(ge=0.0, le=1.0)
    target_distribution: list[TargetDistributionItem] = Field(default_factory=list)


class ReviewRisk(SetupV2Model):
    risk_code: str
    level: Literal["提示", "警告", "严重"]
    title: str
    description: str
    impact: str
    suggestion: str


class ReviewQuestionOption(SetupV2Model):
    value: Any
    label: str


class ReviewQuestion(SetupV2Model):
    question_code: str
    question: str
    options: list[ReviewQuestionOption] = Field(default_factory=list)


class ExperimentOption(SetupV2Model):
    value: str
    label: str
    description: str
    available: bool = True
    unavailable_reason: Optional[str] = None


class ExperimentConfigurationOptions(SetupV2Model):
    metrics: list[ExperimentOption] = Field(default_factory=list)
    validations: list[ExperimentOption] = Field(default_factory=list)
    models: list[ExperimentOption] = Field(default_factory=list)
    search_budgets: list[ExperimentOption] = Field(default_factory=list)


class AIReview(SetupV2Model):
    schema_version: Literal["2.0"] = "2.0"
    dataset_id: str
    dataset_facts: DatasetFacts
    risks: list[ReviewRisk] = Field(default_factory=list)
    questions: list[ReviewQuestion] = Field(default_factory=list)
    configuration_options: ExperimentConfigurationOptions
    source: Literal["rule_based"] = "rule_based"
    reviewed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class FieldDecision(SetupV2Model):
    value: Any = None
    source: DecisionSource
    locked: bool = False
    reason: str = Field(min_length=1)
    display_value: Optional[str] = None


class PlanPreviewIssue(SetupV2Model):
    code: str
    field: str
    level: Literal["警告", "错误"]
    message: str


class PlanPreviewV2Request(SetupV2Model):
    dataset_id: str
    review: AIReview
    control: ExperimentControl = Field(default_factory=ExperimentControl)
    field_decisions: dict[DecisionField, FieldDecision] = Field(default_factory=dict)
    experiment_name: Optional[str] = None
    plan_id: Optional[str] = None
    previous_revision: Optional[int] = Field(default=None, ge=1)
    reproduction_of_run_id: Optional[str] = None


class CapabilityItem(SetupV2Model):
    field: str
    label: str
    status: CapabilityStatus
    requested_value: Any = None
    effective_value: Any = None
    message: str


class CapabilityCheck(SetupV2Model):
    overall_status: CapabilityStatus
    can_confirm: bool
    checked_at: datetime
    items: list[CapabilityItem] = Field(default_factory=list)


class PlanPreviewV2(SetupV2Model):
    schema_version: Literal["2.0"] = "2.0"
    dataset_id: str
    source: Literal["rule_based"] = "rule_based"
    control_mode: Literal["ai_auto", "hybrid", "expert"]
    task_type: FieldDecision
    decisions: dict[DecisionField, FieldDecision]
    plan: ExperimentPlan
    constraint_valid: bool
    issues: list[PlanPreviewIssue] = Field(default_factory=list)
    risks: list[ReviewRisk] = Field(default_factory=list)
    plan_id: Optional[str] = None
    revision: int = Field(default=0, ge=0)
    status: PlanStatus = "draft"
    capability_check: Optional[CapabilityCheck] = None
    reproduction_of_run_id: Optional[str] = None


class PlanConfirmRequest(SetupV2Model):
    revision: int = Field(ge=1)
    confirmed_by: str = Field(default="user", min_length=1, max_length=128)


class ConfirmedPlan(SetupV2Model):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plan_id: str
    revision: int = Field(ge=1)
    dataset_id: str
    experiment_control: ExperimentControl
    field_decisions: dict[DecisionField, FieldDecision]
    experiment_plan: ExperimentPlan
    confirmed_at: datetime
    review_completed_at: Optional[datetime] = None
    plan_generated_at: Optional[datetime] = None
    confirmed_by: str
    status: PlanStatus = "confirmed"
    capability_check: CapabilityCheck
    reproduction_of_run_id: Optional[str] = None


class PlanStateResponse(SetupV2Model):
    plan_id: str
    revision: int = Field(ge=1)
    status: PlanStatus
    preview: PlanPreviewV2
    confirmed_plan: Optional[ConfirmedPlan] = None


class SetupReviewRequest(SetupV2Model):
    dataset_id: str
