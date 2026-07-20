from typing import Any, Literal, Optional

from app.evaluation.classification import calculate_classification_evaluation
from app.evaluation.regression import calculate_regression_evaluation
from app.evaluation.schemas import EvaluationArtifact, EvaluationWarning, OOFPredictionData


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
) -> EvaluationArtifact:
    if not model_id or model_id != model_id.strip() or " " in model_id:
        raise ValueError("model_id must be a stable registry key, not a display name")
    warnings: list[EvaluationWarning] = []
    if predictions.coverage.missing_count:
        warnings.append(EvaluationWarning(code="OOF_COVERAGE_INCOMPLETE", message=f"{predictions.coverage.missing_count} samples have no validation prediction."))
    if predictions.coverage.duplicate_count:
        warnings.append(EvaluationWarning(code="OOF_DUPLICATE_PREDICTIONS", message=f"{predictions.coverage.duplicate_count} duplicate validation writes were detected."))
    classification = regression = None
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
        regression = calculate_regression_evaluation(
            predictions.y_true,
            predictions.y_pred,
            point_limit=regression_point_limit,
            random_seed=random_seed,
        )
        scalar_metrics = {"mae": regression.mae, "mse": regression.mse, "rmse": regression.rmse, "r2": regression.r2}
    else:
        raise ValueError(f"Unsupported evaluation task_type: {task_type}")
    if detail_level == "light":
        if classification is not None:
            classification = classification.model_copy(
                update={"roc_curve": None, "precision_recall_curve": None}
            )
        if regression is not None:
            regression = regression.model_copy(
                update={
                    "points": [],
                    "sample_metadata": regression.sample_metadata.model_copy(
                        update={
                            "sampled": False,
                            "display_count": 0,
                            "sampling_method": None,
                            "random_seed": None,
                        }
                    ),
                }
            )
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
        warnings=warnings,
    )
