import json
from pathlib import Path

import pytest

from app.evaluation.classification import calculate_classification_evaluation
from app.evaluation.regression import calculate_regression_evaluation


GOLDEN_PATH = Path(__file__).parent / "fixtures" / "golden_metrics_sklearn_1_0_2.json"


@pytest.fixture(scope="module")
def golden() -> dict:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


def _assert_float(actual, expected) -> None:
    assert actual == pytest.approx(expected, rel=1e-12, abs=1e-12)


def _assert_class_metrics(actual, expected) -> None:
    assert [item.label for item in actual] == [item["label"] for item in expected]
    for item, reference in zip(actual, expected):
        _assert_float(item.precision, reference["precision"])
        _assert_float(item.recall, reference["recall"])
        _assert_float(item.f1, reference["f1"])
        assert item.support == reference["support"]


def test_binary_metrics_match_frozen_sklearn_reference(golden: dict) -> None:
    case = golden["binary"]
    inputs, expected = case["input"], case["expected"]
    evaluation, _ = calculate_classification_evaluation(
        inputs["y_true"], inputs["y_pred"], "binary_classification",
        inputs["y_score"], "decision_function", positive_label=inputs["positive_label"],
    )
    for metric in ("accuracy", "precision", "recall", "f1", "macro_precision", "macro_recall", "macro_f1", "weighted_f1", "roc_auc", "pr_auc"):
        _assert_float(getattr(evaluation, metric), expected[metric])
    assert evaluation.confusion_matrix.matrix == expected["confusion_matrix"]
    assert evaluation.roc_curve.x == pytest.approx(expected["roc_x"])
    assert evaluation.roc_curve.y == pytest.approx(expected["roc_y"])
    _assert_class_metrics(evaluation.class_metrics, expected["class_metrics"])


def test_multiclass_metrics_match_frozen_sklearn_reference(golden: dict) -> None:
    case = golden["multiclass"]
    inputs, expected = case["input"], case["expected"]
    evaluation, _ = calculate_classification_evaluation(inputs["y_true"], inputs["y_pred"], "multiclass_classification")
    assert evaluation.labels == expected["labels"]
    for metric in ("accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1"):
        _assert_float(getattr(evaluation, metric), expected[metric])
    assert evaluation.confusion_matrix.matrix == expected["confusion_matrix"]
    _assert_class_metrics(evaluation.class_metrics, expected["class_metrics"])


def test_regression_metrics_match_frozen_sklearn_reference(golden: dict) -> None:
    case = golden["regression"]
    inputs, expected = case["input"], case["expected"]
    evaluation = calculate_regression_evaluation(inputs["y_true"], inputs["y_pred"])
    for metric in ("mae", "mse", "rmse", "r2"):
        _assert_float(getattr(evaluation, metric), expected[metric])
    assert [point.residual for point in evaluation.points] == pytest.approx(expected["residuals"])


def test_golden_fixture_records_offline_provenance(golden: dict) -> None:
    provenance = golden["provenance"]
    assert provenance["reference_library"] == "scikit-learn"
    assert provenance["generated_offline"] is True
    assert provenance["pytest_runtime_dependency"] is False
