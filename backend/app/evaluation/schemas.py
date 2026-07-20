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
    positive_label_source: Literal["user", "conventional_boolean", "conventional_numeric_one", "unavailable"]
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


class EvaluationArtifact(EvaluationModel):
    schema_version: Literal["1.0"] = "1.0"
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
    warnings: list[EvaluationWarning] = Field(default_factory=list)


class OOFPredictionData(EvaluationModel):
    sample_positions: list[int]
    y_true: list[Any]
    y_pred: list[Any]
    y_score: Optional[list[Any]] = None
    score_class_order: Optional[list[Any]] = None
    fold_indices: list[int]
    coverage: PredictionCoverage
