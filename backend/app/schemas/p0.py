from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class ColumnSummary(BaseModel):
    name: str
    dtype: str
    missing_count: int = 0
    missing_ratio: float
    unique_count: int
    role_hint: Optional[str] = None


class DatasetSummary(BaseModel):
    dataset_id: str
    filename: str
    source_path: Optional[str] = None
    file_size_bytes: Optional[int] = None
    format: str
    rows: int
    columns: int
    preview: list[dict[str, Any]]
    column_summaries: list[ColumnSummary]
    target_candidates: list[str]
    group_candidates: list[str]


class FullDatasetPreview(BaseModel):
    dataset_id: str
    filename: str
    rows: int
    columns: int
    data: list[dict[str, Any]]


class ExperimentDraft(BaseModel):
    experiment_name: str
    dataset_id: str
    target_column: str
    task_type_override: Optional[Literal["binary_classification", "multiclass_classification", "regression"]] = None
    feature_mode: Literal["all_except_target", "manual"] = "all_except_target"
    feature_columns: list[str] = Field(default_factory=list)
    group_column: Optional[str] = None
    positive_label: Optional[str] = None
    metric: str = "auto"
    validation_strategy: str = "auto"
    trial_budget: Literal["quick", "standard", "deep"] = "quick"
    selection_mode: Literal["agent_auto", "manual"] = "agent_auto"
    selected_models: list[str] = Field(default_factory=list)
    flash_limit_enabled: bool = False
    flash_limit_kb: Optional[int] = None
    ram_limit_enabled: bool = False
    ram_limit_kb: Optional[int] = None
    notes: Optional[str] = None


class PlannerWarning(BaseModel):
    level: Literal["info", "warning", "error"]
    code: str
    message: str


class PlannerPreview(BaseModel):
    plan_id: str
    experiment_name: str
    planner_source: Literal["rule_based", "llm", "mock"] = "mock"
    task_type: str
    recommended_metric: str
    validation_strategy: str
    candidate_models: list[str]
    warnings: list[PlannerWarning]
    yaml_preview: str


class ExperimentRunRequest(BaseModel):
    plan_id: str


class ExperimentRunStatus(BaseModel):
    experiment_id: str
    status: Literal["queued", "running", "completed", "failed"]
    current_stage: str
    current_model: Optional[str] = None
    completed_models: list[str] = Field(default_factory=list)
    failed_models: list[str] = Field(default_factory=list)
    log_lines: list[str] = Field(default_factory=list)


class ResultSummary(BaseModel):
    experiment_id: str
    experiment_name: str
    task_type: str
    primary_metric: str
    best_model: str
    deployment_model: str
    ranking: list[dict[str, Any]]
    config_files: list[str]


class SettingsPreview(BaseModel):
    agent_mode: Literal["auto", "rule", "llm"] = "rule"
    provider: Literal["rule_based", "openai_compatible", "anthropic", "ollama"] = "rule_based"
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    temperature: float = 0.2
    timeout: int = 60
