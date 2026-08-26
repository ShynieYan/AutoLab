from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.p0 import DatasetSummary, ExperimentDraft, PlannerWarning


class PlannerInput(BaseModel):
    dataset_summary: DatasetSummary
    draft: ExperimentDraft


class PlanReason(BaseModel):
    code: str
    message: str


class PlanTask(BaseModel):
    task_type: Literal["classification", "regression"]
    subtype: Optional[str] = None
    positive_label: Optional[str] = None
    reasons: list[PlanReason] = Field(default_factory=list)


class PlanMetric(BaseModel):
    primary: str
    reasons: list[PlanReason] = Field(default_factory=list)


class PlanValidation(BaseModel):
    strategy: str
    group_column: Optional[str] = None
    folds: Optional[int] = None
    reasons: list[PlanReason] = Field(default_factory=list)


class PlanModel(BaseModel):
    id: str
    display_name: str
    reasons: list[PlanReason] = Field(default_factory=list)
    parameter_search_space: Optional[dict[str, list[Any]]] = None
    trial_quota: Optional[int] = Field(default=None, ge=0, le=100)
    class_weight_policy: Optional[Literal["balanced"]] = None
    decision_threshold: Optional[float] = None
    threshold_target_label: Optional[str] = None


class ExcludedModel(BaseModel):
    id: str
    display_name: str
    reason_code: str
    reason: str
    severity: Literal["info", "warning", "error"] = "warning"


class PlanModels(BaseModel):
    included: list[PlanModel] = Field(default_factory=list)
    excluded: list[ExcludedModel] = Field(default_factory=list)


class ResourceConstraints(BaseModel):
    flash_limit_enabled: bool = False
    flash_limit_kb: Optional[int] = None
    ram_limit_enabled: bool = False
    ram_limit_kb: Optional[int] = None

    @model_validator(mode="before")
    @classmethod
    def migrate_legacy_model_size_to_flash(cls, value):
        if not isinstance(value, dict) or "flash_limit_enabled" in value:
            return value
        migrated = dict(value)
        if "model_size_limit_enabled" in value:
            migrated["flash_limit_enabled"] = bool(value.get("model_size_limit_enabled"))
            migrated["flash_limit_kb"] = value.get("model_size_limit_kb")
        return migrated


class ExperimentPlan(BaseModel):
    schema_version: str = "0.1"
    planner_source: Literal["rule_based"] = "rule_based"
    experiment_name: str
    dataset_id: str
    filename: str
    source_path: Optional[str] = None
    rows: int
    columns: int
    trial_budget: Literal["quick", "standard", "deep"] = "quick"
    target_column: str
    feature_columns: list[str]
    group_column: Optional[str] = None
    task: PlanTask
    metric: PlanMetric
    validation: PlanValidation
    models: PlanModels
    resource_constraints: ResourceConstraints = Field(default_factory=ResourceConstraints)
    warnings: list[PlannerWarning] = Field(default_factory=list)
    reasons: list[PlanReason] = Field(default_factory=list)
    yaml_preview: str

    def to_public_dict(self) -> dict[str, Any]:
        return self.model_dump()


class ValidationIssue(BaseModel):
    level: Literal["error", "warning"]
    code: str
    message: str
    path: Optional[str] = None


class ValidationSummary(BaseModel):
    can_compile: bool
    error_count: int
    warning_count: int


class ValidationResult(BaseModel):
    status: Literal["pass", "warning", "failed"]
    hard_errors: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[ValidationIssue] = Field(default_factory=list)
    summary: ValidationSummary


class CompileModelRef(BaseModel):
    id: str
    display_name: str
    source: Literal["planner"] = "planner"


class FilteredModel(BaseModel):
    id: str
    display_name: str
    reason_code: Literal[
        "unsupported_by_engine",
        "unsupported_for_task",
        "dependency_missing",
        "resource_guard",
        "compiler_policy",
    ]
    reason: str
    severity: Literal["info", "warning", "error"] = "warning"
    planner_recommended: bool = True


class ValidationAdjustment(BaseModel):
    field: Literal["validation.strategy", "validation.group_column"]
    original_value: Optional[str] = None
    compiled_value: Optional[str] = None
    reason_code: Literal["engine_mvp_limitation", "unsupported_by_engine"]
    reason: str


class CompileFeedback(BaseModel):
    recommended_models: list[CompileModelRef] = Field(default_factory=list)
    executed_models: list[CompileModelRef] = Field(default_factory=list)
    filtered_models: list[FilteredModel] = Field(default_factory=list)
    validation_adjustments: list[ValidationAdjustment] = Field(default_factory=list)
