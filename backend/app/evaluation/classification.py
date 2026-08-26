from typing import Any, Optional, Sequence

import numpy as np

from app.evaluation.sampling import deterministic_curve_indices, take_positions
from app.evaluation.schemas import ClassificationEvaluation, ClassMetricItem, ConfusionMatrixArtifact, CurveArtifact, EvaluationWarning
from app.evaluation.score_adapter import adapt_binary_score, adapt_multiclass_score


def calculate_classification_evaluation(
    y_true: Sequence[Any], y_pred: Sequence[Any], task_type: str,
    y_score: Optional[Sequence[Any]] = None, score_source: Optional[str] = None,
    score_class_order: Optional[Sequence[Any]] = None, positive_label: Any = None,
    curve_limit: int = 10000,
) -> tuple[ClassificationEvaluation, list[EvaluationWarning]]:
    true_values, pred_values = list(y_true), list(y_pred)
    if len(true_values) != len(pred_values) or not true_values:
        raise ValueError("classification evaluation requires equal, non-empty y_true and y_pred")
    labels = _stable_labels([*true_values, *pred_values])
    matrix = _confusion_matrix(true_values, pred_values, labels)
    class_metrics = _class_metrics(matrix, labels)
    total = int(matrix.sum())
    accuracy = float(np.trace(matrix) / total) if total else None
    supports = matrix.sum(axis=1)
    macro_precision = float(np.mean([item.precision for item in class_metrics]))
    macro_recall = float(np.mean([item.recall for item in class_metrics]))
    macro_f1 = float(np.mean([item.f1 for item in class_metrics]))
    weighted_f1 = float(sum(item.f1 * item.support for item in class_metrics) / total) if total else None
    positive, positive_source = _resolve_positive_label(labels, positive_label, score_class_order)
    warnings: list[EvaluationWarning] = []
    binary = task_type == "binary_classification"
    precision = recall = f1 = roc_auc = pr_auc = None
    roc_artifact = pr_artifact = None
    adapted = adapt_binary_score(y_score, score_source, positive, score_class_order) if binary and positive is not None else None
    multiclass_adapted = adapt_multiclass_score(y_score, score_source, score_class_order, labels) if task_type == "multiclass_classification" else None
    roc_status = pr_status = "not_generated"
    curve_reason = None
    if binary and positive is None:
        curve_reason = "positive_label_unavailable"
        warnings.append(EvaluationWarning(code="POSITIVE_LABEL_UNAVAILABLE", message="Positive class is not explicit or conventionally identifiable; binary ROC/PR metrics are unavailable."))
    elif binary:
        positive_index = labels.index(positive)
        precision, recall, f1 = class_metrics[positive_index].precision, class_metrics[positive_index].recall, class_metrics[positive_index].f1
        binary_truth = np.asarray([value == positive for value in true_values], dtype=bool)
        if len(set(binary_truth.tolist())) < 2:
            curve_reason = "insufficient_class_samples"
            warnings.append(EvaluationWarning(code="SINGLE_CLASS_EVALUATION", message="ROC and PR metrics require both binary classes in y_true."))
        elif adapted and adapted.values is not None:
            roc_x, roc_y, roc_thresholds, roc_auc = _roc(binary_truth, np.asarray(adapted.values, dtype=float))
            pr_x, pr_y, pr_thresholds, pr_auc = _precision_recall(binary_truth, np.asarray(adapted.values, dtype=float))
            roc_artifact = _curve("roc", roc_x, roc_y, roc_thresholds, roc_auc, adapted.source, positive, curve_limit)
            pr_artifact = _curve("precision_recall", pr_x, pr_y, pr_thresholds, pr_auc, adapted.source, positive, curve_limit)
            roc_status = pr_status = "available"
        else:
            curve_reason = adapted.unavailable_reason if adapted else "score_output_unavailable"
            warnings.append(EvaluationWarning(code="CLASSIFICATION_SCORE_UNAVAILABLE", message=adapted.unavailable_reason if adapted else "No score data was provided."))
    elif task_type == "multiclass_classification":
        if multiclass_adapted and multiclass_adapted.values is not None:
            truth_matrix = np.asarray([[value == label for label in labels] for value in true_values], dtype=bool)
            score_matrix = np.asarray(multiclass_adapted.values, dtype=float)
            flat_truth, flat_scores = truth_matrix.ravel(), score_matrix.ravel()
            if len(set(flat_truth.tolist())) < 2:
                curve_reason = "insufficient_class_samples"
                warnings.append(EvaluationWarning(code="SINGLE_CLASS_EVALUATION", message="Multiclass ROC and PR metrics require both positive and negative one-vs-rest targets."))
            else:
                roc_x, roc_y, roc_thresholds, roc_auc = _roc(flat_truth, flat_scores)
                pr_x, pr_y, pr_thresholds, pr_auc = _precision_recall(flat_truth, flat_scores)
                roc_artifact = _curve("roc", roc_x, roc_y, roc_thresholds, roc_auc, multiclass_adapted.source, "micro-average", curve_limit)
                pr_artifact = _curve("precision_recall", pr_x, pr_y, pr_thresholds, pr_auc, multiclass_adapted.source, "micro-average", curve_limit)
                roc_status = pr_status = "available"
        else:
            curve_reason = multiclass_adapted.unavailable_reason if multiclass_adapted else "score_output_unavailable"
            warnings.append(EvaluationWarning(code="CLASSIFICATION_SCORE_UNAVAILABLE", message=curve_reason))
    evaluation = ClassificationEvaluation(
        labels=[str(label) for label in labels], positive_label=str(positive) if positive is not None else None,
        positive_label_source=positive_source,
        confusion_matrix=ConfusionMatrixArtifact(labels=[str(label) for label in labels], matrix=matrix.tolist(), normalized_matrix=_normalize(matrix)),
        class_metrics=class_metrics, accuracy=accuracy, precision=precision, recall=recall, f1=f1,
        macro_precision=macro_precision, macro_recall=macro_recall, macro_f1=macro_f1, weighted_f1=weighted_f1,
        roc_auc=roc_auc, pr_auc=pr_auc, roc_curve=roc_artifact, precision_recall_curve=pr_artifact,
        roc_status=roc_status, pr_status=pr_status,
        roc_unavailable_reason=None if roc_status == "available" else curve_reason,
        pr_unavailable_reason=None if pr_status == "available" else curve_reason,
        score_source=(adapted.source if adapted else multiclass_adapted.source if multiclass_adapted else "unavailable"),
        score_unavailable_reason=(
            None if (adapted and adapted.values is not None) or (multiclass_adapted and multiclass_adapted.values is not None)
            else adapted.unavailable_reason if adapted else multiclass_adapted.unavailable_reason if multiclass_adapted else "Score data unavailable."
        ),
    )
    return evaluation, warnings


def _confusion_matrix(y_true, y_pred, labels) -> np.ndarray:
    matrix = np.zeros((len(labels), len(labels)), dtype=int)
    for actual, predicted in zip(y_true, y_pred):
        matrix[labels.index(actual), labels.index(predicted)] += 1
    return matrix


def _class_metrics(matrix: np.ndarray, labels: list[Any]) -> list[ClassMetricItem]:
    items = []
    for index, label in enumerate(labels):
        tp = int(matrix[index, index]); fp = int(matrix[:, index].sum() - tp); fn = int(matrix[index, :].sum() - tp)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        items.append(ClassMetricItem(label=str(label), precision=precision, recall=recall, f1=f1, support=int(matrix[index, :].sum())))
    return items


def _roc(y_true: np.ndarray, scores: np.ndarray):
    thresholds = np.r_[np.inf, np.unique(scores)[::-1]]
    positives, negatives = y_true.sum(), (~y_true).sum()
    tpr = [0.0]; fpr = [0.0]
    for threshold in thresholds[1:]:
        predicted = scores >= threshold
        tpr.append(float((predicted & y_true).sum() / positives)); fpr.append(float((predicted & ~y_true).sum() / negatives))
    return fpr, tpr, None, float(np.trapz(tpr, fpr))


def _precision_recall(y_true: np.ndarray, scores: np.ndarray):
    thresholds = np.unique(scores)[::-1]
    precision, recall = [1.0], [0.0]
    positives = y_true.sum()
    for threshold in thresholds:
        predicted = scores >= threshold
        tp = (predicted & y_true).sum(); selected = predicted.sum()
        precision.append(float(tp / selected) if selected else 1.0); recall.append(float(tp / positives))
    leading_threshold = float(thresholds[0]) + max(1e-12, abs(float(thresholds[0])) * 1e-12)
    aligned_thresholds = [leading_threshold, *[float(item) for item in thresholds]]
    order = np.argsort(recall)
    sorted_recall = np.asarray(recall)[order]; sorted_precision = np.asarray(precision)[order]
    sorted_thresholds = np.asarray(aligned_thresholds)[order]
    return sorted_recall.tolist(), sorted_precision.tolist(), sorted_thresholds.tolist(), float(np.trapz(sorted_precision, sorted_recall))


def _stable_labels(values: Sequence[Any]) -> list[Any]:
    labels = []
    for value in values:
        value = value.item() if isinstance(value, np.generic) else value
        if not any(value == existing and type(value) is type(existing) for existing in labels): labels.append(value)
    return labels


def _resolve_positive_label(labels, explicit, score_class_order=None):
    if explicit is not None:
        exact = next((label for label in labels if explicit == label and type(explicit) is type(label)), None)
        if exact is not None:
            return exact, "user"
        string_match = [label for label in labels if str(label) == str(explicit)]
        if len(string_match) == 1:
            return string_match[0], "user"
    if labels and all(isinstance(label, (bool, np.bool_)) for label in labels) and any(bool(label) for label in labels): return True, "conventional_boolean"
    numeric_one = next((label for label in labels if not isinstance(label, (bool, np.bool_)) and isinstance(label, (int, float, np.number)) and label == 1), None)
    if numeric_one is not None:
        return numeric_one, "conventional_numeric_one"
    if score_class_order is not None and len(score_class_order) == 2:
        candidate = score_class_order[-1]
        if any(candidate == label and type(candidate) is type(label) for label in labels):
            return candidate, "model_class_order"
    return None, "unavailable"


def _normalize(matrix):
    sums = matrix.sum(axis=1, keepdims=True)
    return np.divide(matrix, sums, out=np.zeros_like(matrix, dtype=float), where=sums != 0).tolist()


def _curve(kind, x, y, thresholds, auc, source, positive, limit):
    positions = deterministic_curve_indices(len(x), limit)
    sampled_thresholds = take_positions(thresholds, [position for position in positions if thresholds is not None and position < len(thresholds)]) if thresholds is not None else None
    return CurveArtifact(curve_type=kind, x=take_positions(x, positions), y=take_positions(y, positions), thresholds=sampled_thresholds, auc=auc, source=source, positive_label=str(positive))
