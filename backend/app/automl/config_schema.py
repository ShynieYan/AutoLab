from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator


class ExperimentBlock(BaseModel):
    name: str
    dataset_id: str
    random_seed: int = 42


class DatasetBlock(BaseModel):
    filename: str
    source_path: Optional[str] = None
    rows: int
    columns: int


class DataBlock(BaseModel):
    target: str
    features: list[str]
    group: Optional[str] = None


class TaskBlock(BaseModel):
    type: Literal["classification", "regression"]
    subtype: Optional[str] = None
    positive_label: Optional[str] = None


class MetricBlock(BaseModel):
    primary: str
    direction: Literal["maximize", "minimize"]


class ValidationBlock(BaseModel):
    strategy: str
    group_column: Optional[str] = None
    n_splits: Optional[int] = None
    shuffle: bool = False


class PreprocessingBlock(BaseModel):
    missing_values: dict[str, str] = Field(default_factory=lambda: {"strategy": "auto"})
    categorical: dict[str, str] = Field(default_factory=lambda: {"strategy": "auto"})
    scaling: dict[str, str] = Field(default_factory=lambda: {"strategy": "auto"})


class ModelBlock(BaseModel):
    id: str
    enabled: bool = True
    search_space: str
    parameter_search_space: Optional[dict[str, list[Any]]] = None
    trial_quota: Optional[int] = Field(default=None, ge=0, le=100)
    class_weight_policy: Optional[Literal["balanced"]] = None
    decision_threshold: Optional[float] = None
    threshold_target_label: Optional[str] = None


class SearchSpaceBlock(BaseModel):
    budget: Literal["quick", "standard", "deep"]
    method: str = "grid"
    size: Literal["small", "medium", "placeholder"]
    max_trials: Optional[int] = None


class ResourceConstraintsBlock(BaseModel):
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


class OutputBlock(BaseModel):
    experiment_dir: Optional[str] = None
    save_models: bool = True
    save_predictions: bool = True
    save_report_data: bool = True
    save_logs: bool = True


class ProvenanceBlock(BaseModel):
    planner_source: str
    experiment_plan_schema_version: str
    validation_status: str


class ExperimentConfig(BaseModel):
    schema_version: str = "0.1"
    experiment: ExperimentBlock
    dataset: DatasetBlock
    data: DataBlock
    task: TaskBlock
    metric: MetricBlock
    validation: ValidationBlock
    preprocessing: PreprocessingBlock = Field(default_factory=PreprocessingBlock)
    models: list[ModelBlock]
    search_space: SearchSpaceBlock
    resource_constraints: ResourceConstraintsBlock = Field(default_factory=ResourceConstraintsBlock)
    output: OutputBlock = Field(default_factory=OutputBlock)
    provenance: ProvenanceBlock
    compiler: dict[str, Any] = Field(default_factory=dict)


class ModelRankingItem(BaseModel):
    rank: int
    model_id: str
    score: float
    metric: str
    best_params: dict[str, Any] = Field(default_factory=dict)
    fit_time_sec: float


class FailedModelItem(BaseModel):
    model_id: str
    error: str


class ExperimentRunResult(BaseModel):
    status: Literal["completed", "failed"]
    experiment_id: str
    best_model: Optional[str] = None
    ranking: list[ModelRankingItem] = Field(default_factory=list)
    metrics: dict[str, dict[str, Any]] = Field(default_factory=dict)
    failed_models: list[FailedModelItem] = Field(default_factory=list)
    logs: list[str] = Field(default_factory=list)
