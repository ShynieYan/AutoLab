from typing import Any, Optional

from app.evaluation.schemas import EvaluationArtifact


def classification_objective_metrics(artifact: Optional[EvaluationArtifact]) -> dict[str, Any]:
    """Derive label-aware recall objectives without guessing a positive class."""
    if artifact is None:
        return {"evidence_status": "missing"}
    classification = artifact.classification
    if classification is None:
        return {"evidence_status": "unsupported", "task_type": artifact.task_type}
    usable = [item for item in classification.class_metrics if item.recall is not None]
    if not usable:
        return {"evidence_status": "missing", "task_type": artifact.task_type}
    minority = min(usable, key=lambda item: (item.support, classification.labels.index(item.label) if item.label in classification.labels else 10**9))
    worst = min(usable, key=lambda item: (item.recall, classification.labels.index(item.label) if item.label in classification.labels else 10**9))
    result: dict[str, Any] = {
        "evidence_status": "available",
        "minority_recall": minority.recall,
        "minority_precision": minority.precision,
        "minority_class_label": minority.label,
        "minority_class_support": minority.support,
        "worst_class_recall": worst.recall,
        "worst_class_precision": worst.precision,
        "worst_class_label": worst.label,
        "macro_f1": classification.macro_f1,
        "macro_precision": classification.macro_precision,
    }
    if classification.positive_label is not None:
        positive = next((item for item in usable if item.label == classification.positive_label), None)
        if positive is not None:
            result.update({
                "positive_class_recall": positive.recall,
                "positive_class_label": positive.label,
                "positive_label_source": classification.positive_label_source,
            })
    return result


def objective_value(metrics: dict[str, Any], metric: str) -> Optional[float]:
    value = metrics.get(metric)
    return float(value) if isinstance(value, (int, float)) else None


def threshold_satisfied(value: float, operator: str, target: float, tolerance: float) -> bool:
    if operator == ">=":
        return value + tolerance >= target
    if operator == "<=":
        return value - tolerance <= target
    return True
