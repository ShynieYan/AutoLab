from typing import Any, Optional

from app.automl.model_registry import get_model_spec
from app.evaluation.schemas import EvaluationArtifact


CLASS_WEIGHT_MODELS = {
    "logistic_regression", "svm", "decision_tree_classifier", "random_forest",
}


def supports_class_weight(model_id: str) -> bool:
    return model_id in CLASS_WEIGHT_MODELS


def supports_threshold_tuning(model_id: str) -> bool:
    try:
        spec = get_model_spec(model_id, "classification")
    except Exception:
        return False
    return spec.supports_probability or spec.supports_decision_function


def default_threshold(model_id: str) -> float:
    spec = get_model_spec(model_id, "classification")
    return 0.5 if spec.supports_probability else 0.0


def propose_oof_threshold(artifact: Optional[EvaluationArtifact], model_id: str) -> Optional[dict[str, Any]]:
    """Select a deterministic recall-improving threshold from OOF PR evidence only."""
    if artifact is None or artifact.classification is None:
        return None
    curve = artifact.classification.precision_recall_curve
    positive_label = artifact.classification.positive_label
    if curve is None or positive_label is None or not curve.thresholds:
        return None
    target = next((item for item in artifact.classification.class_metrics if item.label == positive_label), None)
    if target is None or target.recall is None or target.precision is None:
        return None
    candidates = []
    for recall, precision, threshold in zip(curve.x, curve.y, curve.thresholds):
        if threshold is None:
            continue
        if recall >= min(1.0, target.recall + 0.05):
            candidates.append((precision, recall, float(threshold)))
    if not candidates:
        return None
    precision, recall, threshold = max(candidates, key=lambda item: (item[0], item[1], -abs(item[2] - default_threshold(model_id))))
    before = default_threshold(model_id)
    if abs(threshold - before) < 1e-12:
        return None
    return {
        "before_threshold": before, "after_threshold": threshold,
        "target_class_label": positive_label,
        "before_recall": target.recall, "after_recall": recall,
        "before_precision": target.precision, "after_precision": precision,
        "primary_metric_change": None,
        "evidence_refs": ["evaluation_artifact", "oof_precision_recall_curve"],
        "risk": "少数类 Recall 预计提升，但 Precision 可能下降，需结合下一轮 OOF 结果确认。",
    }
