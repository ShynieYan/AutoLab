import math

from app.evaluation.classification import calculate_classification_evaluation


def _codes(warnings):
    return {warning.code for warning in warnings}


def test_binary_probability_metrics_and_curves() -> None:
    evaluation, warnings = calculate_classification_evaluation([0, 0, 1, 1], [0, 1, 1, 1], "binary_classification", [[0.9, 0.1], [0.4, 0.6], [0.2, 0.8], [0.1, 0.9]], "predict_proba", [0, 1])
    assert evaluation.positive_label == "1"
    assert evaluation.accuracy == 0.75
    assert evaluation.roc_curve is not None
    assert evaluation.precision_recall_curve is not None
    assert math.isfinite(evaluation.roc_auc)
    assert not warnings


def test_string_labels_without_positive_still_generate_macro_metrics() -> None:
    evaluation, warnings = calculate_classification_evaluation(["no", "yes", "yes"], ["no", "no", "yes"], "binary_classification", [0.1, 0.4, 0.9], "decision_function")
    assert evaluation.accuracy is not None
    assert evaluation.macro_f1 is not None
    assert evaluation.roc_curve is None
    assert "POSITIVE_LABEL_UNAVAILABLE" in _codes(warnings)


def test_string_labels_use_score_class_order_when_available() -> None:
    evaluation, warnings = calculate_classification_evaluation(
        ["no", "yes", "yes"], ["no", "no", "yes"], "binary_classification",
        [[0.9, 0.1], [0.6, 0.4], [0.1, 0.9]], "predict_proba", ["no", "yes"],
    )
    assert evaluation.positive_label == "yes"
    assert evaluation.positive_label_source == "model_class_order"
    assert evaluation.roc_curve is not None
    assert not warnings


def test_explicit_string_positive_enables_decision_curve() -> None:
    evaluation, _ = calculate_classification_evaluation(["control", "case", "case"], ["control", "case", "control"], "binary_classification", [-1.0, 2.0, 0.2], "decision_function", positive_label="case")
    assert evaluation.positive_label_source == "user"
    assert evaluation.roc_auc is not None


def test_boolean_true_is_positive() -> None:
    evaluation, _ = calculate_classification_evaluation([False, True], [False, True], "binary_classification", [0.1, 0.9], "predict_proba")
    assert evaluation.positive_label == "True"
    assert evaluation.positive_label_source == "conventional_boolean"


def test_single_class_input_degrades_curves_safely() -> None:
    evaluation, warnings = calculate_classification_evaluation([1, 1], [1, 1], "binary_classification", [0.8, 0.9], "predict_proba")
    assert evaluation.confusion_matrix.matrix == [[2]]
    assert evaluation.roc_curve is None
    assert "SINGLE_CLASS_EVALUATION" in _codes(warnings)


def test_three_class_metrics_have_stable_first_seen_order_and_zero_division() -> None:
    evaluation, warnings = calculate_classification_evaluation(["b", "a", "c", "a"], ["b", "a", "a", "a"], "multiclass_classification")
    assert evaluation.labels == ["b", "a", "c"]
    assert len(evaluation.confusion_matrix.matrix) == 3
    assert evaluation.class_metrics[2].precision == 0
    assert evaluation.roc_curve is None
    assert "CLASSIFICATION_SCORE_UNAVAILABLE" in _codes(warnings)


def test_three_class_probability_scores_generate_micro_average_curves() -> None:
    evaluation, warnings = calculate_classification_evaluation(
        ["b", "a", "c", "a", "b", "c"],
        ["b", "a", "c", "b", "b", "a"],
        "multiclass_classification",
        [[0.8, 0.1, 0.1], [0.1, 0.8, 0.1], [0.1, 0.2, 0.7], [0.5, 0.4, 0.1], [0.7, 0.2, 0.1], [0.2, 0.5, 0.3]],
        "predict_proba",
        ["b", "a", "c"],
    )
    assert evaluation.roc_status == "available"
    assert evaluation.pr_status == "available"
    assert evaluation.roc_curve is not None
    assert evaluation.precision_recall_curve is not None
    assert evaluation.roc_curve.positive_label == "micro-average"
    assert evaluation.roc_auc is not None
    assert evaluation.pr_auc is not None
    assert not warnings
