from typing import Any, Literal, Optional

from app.evaluation.classification import calculate_classification_evaluation
from app.evaluation.comparison import fold_stability
from app.evaluation.regression import calculate_regression_evaluation, calculate_residual_summary
from app.evaluation.schemas import EvaluationArtifact, EvaluationWarning, LearningCurveArtifact, ModelResourceArtifact, OOFPredictionData, PermutationImportanceArtifact

LIGHT_REGRESSION_POINT_LIMIT = 300


def build_evaluation_artifact(
    model_id: str,
    trial_id: Any,
    task_type: str,
    validation_strategy: str,
    primary_metric: str,
    predictions: OOFPredictionData,
    score_source: Optional[str] = None,
    positive_label: Any = None,
    random_seed: int = 42,
    detail_level: Literal["light", "full"] = "full",
    regression_point_limit: int = 1500,
    fold_scores: Optional[list[float]] = None,
    fit_time_sec: Optional[float] = None,
    search_evaluation_time_sec: Optional[float] = None,
    model_size_kb: Optional[int] = None,
    inference_benchmark: Optional[dict[str, Any]] = None,
    best_params: Optional[dict[str, Any]] = None,
    learning_curve: Optional[LearningCurveArtifact] = None,
    permutation_importance: Optional[PermutationImportanceArtifact] = None,
) -> EvaluationArtifact:
    if not model_id or model_id != model_id.strip() or " " in model_id:
        raise ValueError("model_id must be a stable registry key, not a display name")
    warnings: list[EvaluationWarning] = []
    if predictions.coverage.missing_count:
        warnings.append(EvaluationWarning(code="OOF_COVERAGE_INCOMPLETE", message=f"{predictions.coverage.missing_count} samples have no validation prediction."))
    if predictions.coverage.duplicate_count:
        warnings.append(EvaluationWarning(code="OOF_DUPLICATE_PREDICTIONS", message=f"{predictions.coverage.duplicate_count} duplicate validation writes were detected."))
    classification = regression = residual_summary = None
    scalar_metrics: dict[str, Optional[float]] = {}
    if task_type in {"binary_classification", "multiclass_classification"}:
        classification, calculation_warnings = calculate_classification_evaluation(
            predictions.y_true, predictions.y_pred, task_type, predictions.y_score, score_source, predictions.score_class_order, positive_label
        )
        warnings.extend(calculation_warnings)
        scalar_metrics = {
            "accuracy": classification.accuracy,
            "precision": classification.precision,
            "recall": classification.recall,
            "f1": classification.f1,
            "macro_precision": classification.macro_precision,
            "macro_recall": classification.macro_recall,
            "macro_f1": classification.macro_f1,
            "weighted_f1": classification.weighted_f1,
            "roc_auc": classification.roc_auc,
            "pr_auc": classification.pr_auc,
        }
    elif task_type == "regression":
        effective_point_limit = min(regression_point_limit, LIGHT_REGRESSION_POINT_LIMIT) if detail_level == "light" else regression_point_limit
        regression = calculate_regression_evaluation(
            predictions.y_true,
            predictions.y_pred,
            point_limit=effective_point_limit,
            random_seed=random_seed,
        )
        residual_summary = calculate_residual_summary(predictions.y_true, predictions.y_pred)
        scalar_metrics = {"mae": regression.mae, "mse": regression.mse, "rmse": regression.rmse, "r2": regression.r2}
    else:
        raise ValueError(f"Unsupported evaluation task_type: {task_type}")
    metric_direction = "minimize" if primary_metric in {"mae", "mse", "rmse", "log_loss"} else "maximize"
    return EvaluationArtifact(
        detail_level=detail_level,
        model_id=model_id,
        trial_id=trial_id,
        task_type=task_type,
        validation_strategy=validation_strategy,
        primary_metric=primary_metric,
        prediction_coverage=predictions.coverage,
        scalar_metrics=scalar_metrics,
        classification=classification,
        regression=regression,
        residual_summary=residual_summary,
        fold_stability=fold_stability(primary_metric, fold_scores),
        resources=ModelResourceArtifact(
            fit_time_sec=fit_time_sec,
            search_evaluation_time_sec=search_evaluation_time_sec,
            serialized_size_kb=model_size_kb,
            size_measurement="serialized_deployment_bundle" if model_size_kb is not None else None,
            **(inference_benchmark or {}),
        ),
        best_params=best_params or {},
        learning_curve=learning_curve or LearningCurveArtifact(
            status="not_generated",
            metric=primary_metric,
            metric_direction=metric_direction,
            validation_strategy=validation_strategy,
            random_seed=random_seed,
            unavailable_reason="not_requested_for_this_model",
        ),
        permutation_importance=permutation_importance or PermutationImportanceArtifact(
            status="not_generated",
            metric=primary_metric,
            metric_direction=metric_direction,
            random_seed=random_seed,
            unavailable_reason="not_requested_for_this_model",
        ),
        warnings=warnings,
    )
