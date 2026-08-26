import copy

import pytest

from app.evaluation.service import build_evaluation_artifact
from tests.evaluation.factories import binary_oof, regression_oof


def test_service_builds_classification_artifact_without_mutating_input() -> None:
    predictions = binary_oof()
    before = copy.deepcopy(predictions.model_dump(mode="json"))
    artifact = build_evaluation_artifact("logistic_regression", 1, "binary_classification", "stratified_k_fold", "f1", predictions, "predict_proba")
    assert artifact.classification is not None
    assert predictions.model_dump(mode="json") == before


def test_service_builds_regression_artifact() -> None:
    artifact = build_evaluation_artifact("ridge", "trial-1", "regression", "k_fold", "rmse", regression_oof())
    assert artifact.regression is not None
    assert artifact.scalar_metrics["rmse"] == artifact.regression.rmse


def test_light_artifact_keeps_bounded_display_evidence_and_metrics() -> None:
    classification = build_evaluation_artifact(
        "logistic_regression", 1, "binary_classification", "stratified_k_fold", "f1",
        binary_oof(), "predict_proba", detail_level="light",
    )
    regression = build_evaluation_artifact(
        "ridge", 1, "regression", "k_fold", "rmse", regression_oof(), detail_level="light"
    )

    assert classification.detail_level == "light"
    assert classification.classification is not None
    assert classification.classification.confusion_matrix.matrix
    assert classification.classification.roc_auc is not None
    assert classification.classification.roc_curve is not None
    assert classification.classification.precision_recall_curve is not None
    assert classification.classification.roc_status == "available"
    assert regression.regression is not None
    assert regression.scalar_metrics["rmse"] == regression.regression.rmse
    assert regression.regression.points
    assert regression.regression.sample_metadata.original_count > 0
    assert regression.regression.sample_metadata.display_count > 0
    assert regression.regression.sample_metadata.display_count <= 300


def test_service_rejects_display_name_format() -> None:
    with pytest.raises(ValueError):
        build_evaluation_artifact("Random Forest", 1, "binary_classification", "stratified_k_fold", "f1", binary_oof())


def test_partial_coverage_adds_warning() -> None:
    predictions = binary_oof()
    predictions.coverage.missing_count = 1
    predictions.coverage.complete_oof = False
    artifact = build_evaluation_artifact("logistic_regression", 1, "binary_classification", "stratified_k_fold", "f1", predictions, "predict_proba")
    assert "OOF_COVERAGE_INCOMPLETE" in {warning.code for warning in artifact.warnings}
