from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field


class EvaluationModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class PredictionCoverage(EvaluationModel):
    original_count: int = Field(ge=0)
    predicted_count: int = Field(ge=0)
    missing_count: int = Field(ge=0)
    duplicate_count: int = Field(ge=0)
    complete_oof: bool


class EvaluationWarning(EvaluationModel):
    code: str
    message: str
    severity: Literal["info", "warning", "critical"] = "warning"


class ConfusionMatrixArtifact(EvaluationModel):
    labels: list[str]
    matrix: list[list[int]]
    normalized_matrix: Optional[list[list[float]]] = None


class ClassMetricItem(EvaluationModel):
    label: str
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1: Optional[float] = None
    support: int = Field(ge=0)


class CurveArtifact(EvaluationModel):
    curve_type: Literal["roc", "precision_recall"]
    x: list[float]
    y: list[float]
    thresholds: Optional[list[float]] = None
    auc: Optional[float] = None
    source: Optional[Literal["predict_proba", "decision_function"]] = None
    positive_label: Optional[str] = None


class ClassificationEvaluation(EvaluationModel):
    labels: list[str]
    positive_label: Optional[str] = None
    positive_label_source: Literal["user", "conventional_boolean", "conventional_numeric_one", "model_class_order", "unavailable"]
    confusion_matrix: ConfusionMatrixArtifact
    class_metrics: list[ClassMetricItem]
    accuracy: Optional[float] = None
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1: Optional[float] = None
    macro_precision: Optional[float] = None
    macro_recall: Optional[float] = None
    macro_f1: Optional[float] = None
    weighted_f1: Optional[float] = None
    roc_auc: Optional[float] = None
    pr_auc: Optional[float] = None
    roc_curve: Optional[CurveArtifact] = None
    precision_recall_curve: Optional[CurveArtifact] = None
    roc_status: Literal["available", "not_applicable", "not_generated", "generation_failed"] = "not_generated"
    pr_status: Literal["available", "not_applicable", "not_generated", "generation_failed"] = "not_generated"
    roc_unavailable_reason: Optional[str] = None
    pr_unavailable_reason: Optional[str] = None
    score_source: Literal["predict_proba", "decision_function", "unavailable"] = "unavailable"
    score_unavailable_reason: Optional[str] = None


class PlotSampleMetadata(EvaluationModel):
    sampled: bool
    original_count: int = Field(ge=0)
    display_count: int = Field(ge=0)
    sampling_method: Optional[str] = None
    random_seed: Optional[int] = None


class RegressionPoint(EvaluationModel):
    sample_position: int = Field(ge=0)
    true_value: float
    predicted_value: float
    residual: float


class RegressionEvaluation(EvaluationModel):
    mae: Optional[float] = None
    mse: Optional[float] = None
    rmse: Optional[float] = None
    r2: Optional[float] = None
    points: list[RegressionPoint]
    sample_metadata: PlotSampleMetadata


class ResidualSummaryArtifact(EvaluationModel):
    mean: Optional[float] = None
    std: Optional[float] = None
    median: Optional[float] = None
    p05: Optional[float] = None
    p25: Optional[float] = None
    p75: Optional[float] = None
    p95: Optional[float] = None
    minimum: Optional[float] = None
    maximum: Optional[float] = None


class FoldStabilityArtifact(EvaluationModel):
    metric: str
    scores: list[float] = Field(default_factory=list)
    mean: Optional[float] = None
    std: Optional[float] = None
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    fold_count: int = Field(default=0, ge=0)
    status: Literal["available", "unavailable"] = "unavailable"
    unavailable_reason: Optional[str] = None


class ModelResourceArtifact(EvaluationModel):
    fit_time_sec: Optional[float] = Field(default=None, ge=0)
    search_evaluation_time_sec: Optional[float] = Field(default=None, ge=0)
    serialized_size_kb: Optional[int] = Field(default=None, ge=0)
    size_measurement: Optional[Literal["serialized_deployment_bundle"]] = None
    inference_status: Literal["available", "not_applicable", "not_generated", "generation_failed"] = "not_generated"
    inference_latency_median_ms: Optional[float] = Field(default=None, ge=0)
    inference_latency_p95_ms: Optional[float] = Field(default=None, ge=0)
    inference_benchmark_samples: int = Field(default=0, ge=0)
    inference_benchmark_repeats: int = Field(default=0, ge=0)
    inference_unavailable_reason: Optional[str] = None


DiagnosticStatus = Literal["available", "unavailable", "generation_failed", "not_generated"]


class LearningCurvePoint(EvaluationModel):
    train_fraction: float = Field(gt=0, le=1)
    train_size: int = Field(ge=1)
    train_score: float
    validation_score: float
    train_score_std: float = Field(ge=0)
    validation_score_std: float = Field(ge=0)
    successful_folds: int = Field(ge=1)


class LearningCurveArtifact(EvaluationModel):
    status: DiagnosticStatus = "not_generated"
    metric: str
    metric_direction: Literal["maximize", "minimize"]
    points: list[LearningCurvePoint] = Field(default_factory=list)
    requested_fractions: list[float] = Field(default_factory=lambda: [0.2, 0.4, 0.6, 0.8, 1.0])
    validation_strategy: str
    random_seed: int
    diagnostic_time_sec: float = Field(default=0, ge=0)
    missing_reasons: list[str] = Field(default_factory=list)
    unavailable_reason: Optional[str] = None


class PermutationImportanceItem(EvaluationModel):
    rank: int = Field(ge=1)
    feature_name: str
    importance_mean: float
    importance_std: float = Field(ge=0)


class PermutationImportanceArtifact(EvaluationModel):
    status: DiagnosticStatus = "not_generated"
    metric: str
    metric_direction: Literal["maximize", "minimize"]
    items: list[PermutationImportanceItem] = Field(default_factory=list)
    n_repeats: int = Field(default=3, ge=1)
    random_seed: int
    evaluated_folds: int = Field(default=0, ge=0)
    evaluated_sample_count: int = Field(default=0, ge=0)
    diagnostic_time_sec: float = Field(default=0, ge=0)
    feature_limit: int = Field(default=100, ge=1)
    truncated: bool = False
    unavailable_reason: Optional[str] = None
    limitations: list[str] = Field(default_factory=list)


class ModelComparisonRow(EvaluationModel):
    rank: Optional[int] = Field(default=None, ge=1)
    model_id: str
    display_name: str
    model_type: str
    primary_metric: str
    primary_score: Optional[float] = None
    fit_time_sec: Optional[float] = Field(default=None, ge=0)
    inference_status: Literal["available", "not_applicable", "not_generated", "generation_failed"] = "not_generated"
    inference_latency_median_ms: Optional[float] = Field(default=None, ge=0)
    inference_latency_p95_ms: Optional[float] = Field(default=None, ge=0)
    model_size_kb: Optional[int] = Field(default=None, ge=0)
    fold_stability: Optional[FoldStabilityArtifact] = None
    status: Literal["completed", "failed"]
    is_best: bool = False
    detail_level: Literal["light", "full", "unavailable"] = "unavailable"
    roc_status: Literal["available", "not_applicable", "not_generated", "generation_failed"] = "not_applicable"
    pr_status: Literal["available", "not_applicable", "not_generated", "generation_failed"] = "not_applicable"
    warning_codes: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class ModelComparisonSummary(EvaluationModel):
    schema_version: Literal["1.1", "1.2"] = "1.2"
    run_id: Optional[str] = None
    task_type: Literal["classification", "regression"]
    primary_metric: str
    metric_direction: Literal["maximize", "minimize"]
    best_model_id: Optional[str] = None
    rows: list[ModelComparisonRow] = Field(default_factory=list)
    generation_failures: list[dict[str, str]] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class EvaluationArtifact(EvaluationModel):
    schema_version: Literal["1.0", "1.1", "1.2"] = "1.2"
    detail_level: Literal["light", "full"] = "full"
    model_id: str
    trial_id: Optional[Union[int, str]] = None
    task_type: Literal["binary_classification", "multiclass_classification", "regression"]
    validation_strategy: str
    primary_metric: str
    prediction_coverage: PredictionCoverage
    scalar_metrics: dict[str, Optional[float]] = Field(default_factory=dict)
    classification: Optional[ClassificationEvaluation] = None
    regression: Optional[RegressionEvaluation] = None
    residual_summary: Optional[ResidualSummaryArtifact] = None
    fold_stability: Optional[FoldStabilityArtifact] = None
    resources: Optional[ModelResourceArtifact] = None
    best_params: dict[str, Any] = Field(default_factory=dict)
    learning_curve: Optional[LearningCurveArtifact] = None
    permutation_importance: Optional[PermutationImportanceArtifact] = None
    warnings: list[EvaluationWarning] = Field(default_factory=list)


class OOFPredictionData(EvaluationModel):
    sample_positions: list[int]
    y_true: list[Any]
    y_pred: list[Any]
    y_score: Optional[list[Any]] = None
    score_class_order: Optional[list[Any]] = None
    fold_indices: list[int]
    coverage: PredictionCoverage
