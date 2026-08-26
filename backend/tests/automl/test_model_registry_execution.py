from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.automl.model_registry import get_model_spec, list_model_specs
from app.automl.runner import run_config_with_artifacts
from tests.automl.test_runner_evaluation_integration import _classification_config, _regression_config


CLASSIFICATION_IDS = {
    "logistic_regression", "decision_tree_classifier", "random_forest", "svm",
    "knn_classifier", "gaussian_nb", "gradient_boosting_classifier", "xgboost_classifier",
}
REGRESSION_IDS = {
    "linear_regression", "ridge", "decision_tree_regressor", "random_forest_regressor",
    "svr", "knn_regressor", "gradient_boosting_regressor", "xgboost_regressor",
}


def test_registry_is_the_complete_capability_source() -> None:
    assert {item.model_id for item in list_model_specs("classification")} == CLASSIFICATION_IDS
    assert {item.model_id for item in list_model_specs("regression")} == REGRESSION_IDS
    for item in list_model_specs():
        payload = item.to_capability()
        assert payload["display_name_cn"]
        assert payload["dependency_status"] in {"available", "missing"}
        assert payload["memory_level"]
        assert payload["training_cost_level"]
        assert get_model_spec(item.model_id, item.task_type) is item


def test_all_available_classification_models_really_run_and_rank(tmp_path: Path) -> None:
    path = tmp_path / "classification.csv"
    rng = np.random.RandomState(21)
    x1 = rng.normal(size=72)
    x2 = rng.normal(size=72)
    target = (x1 + x2 * .4 > 0).astype(int)
    pd.DataFrame({"x1": x1, "x2": x2, "target": target}).to_csv(path, index=False)
    model_ids = [item.model_id for item in list_model_specs("classification", available_only=True)]

    bundle = run_config_with_artifacts(_classification_config(path, model_ids), tmp_path / "classification.yaml")
    result = bundle.result

    ranked = {item.model_id for item in result.ranking}
    assert len(ranked) >= 5
    assert ranked == set(model_ids)
    assert not result.failed_models
    assert set(bundle.artifacts) == set(model_ids)
    for artifact in bundle.artifacts.values():
        assert artifact.classification is not None
        assert artifact.classification.confusion_matrix.matrix
        assert artifact.classification.class_metrics
        assert artifact.classification.roc_status == "available"
        assert artifact.classification.pr_status == "available"
        assert artifact.classification.roc_curve is not None
        assert artifact.classification.precision_recall_curve is not None
        assert artifact.fold_stability.status == "available"
        assert artifact.prediction_coverage.complete_oof is True
    if get_model_spec("xgboost_classifier", "classification").available:
        assert "xgboost_classifier" in ranked


def test_all_available_regression_models_really_run_and_rank(tmp_path: Path) -> None:
    path = tmp_path / "regression.csv"
    rng = np.random.RandomState(22)
    x1 = rng.normal(size=90)
    x2 = rng.normal(size=90)
    target = x1 * 2.5 - x2 * .7 + rng.normal(scale=.05, size=90)
    pd.DataFrame({"x1": x1, "x2": x2, "target": target}).to_csv(path, index=False)
    model_ids = [item.model_id for item in list_model_specs("regression", available_only=True)]
    config = _regression_config(path, model_ids)
    config.dataset.rows = 90

    bundle = run_config_with_artifacts(config, tmp_path / "regression.yaml")
    result = bundle.result

    ranked = {item.model_id for item in result.ranking}
    assert len(ranked) >= 4
    assert ranked == set(model_ids)
    assert not result.failed_models
    assert set(bundle.artifacts) == set(model_ids)
    for artifact in bundle.artifacts.values():
        assert artifact.regression is not None
        assert artifact.regression.points
        assert artifact.regression.sample_metadata.display_count > 0
        assert artifact.residual_summary is not None
        assert artifact.prediction_coverage.complete_oof is True
    if get_model_spec("xgboost_regressor", "regression").available:
        assert "xgboost_regressor" in ranked


def test_all_available_multiclass_models_generate_micro_average_curves(tmp_path: Path) -> None:
    path = tmp_path / "multiclass.csv"
    rng = np.random.RandomState(24)
    x1 = rng.normal(size=90)
    x2 = rng.normal(size=90)
    target = np.asarray(["a", "b", "c"] * 30)
    pd.DataFrame({"x1": x1, "x2": x2, "target": target}).to_csv(path, index=False)
    model_ids = [item.model_id for item in list_model_specs("classification", available_only=True)]

    bundle = run_config_with_artifacts(
        _classification_config(path, model_ids, subtype="multiclass"),
        tmp_path / "multiclass.yaml",
    )

    assert not bundle.result.failed_models
    for artifact in bundle.artifacts.values():
        assert artifact.classification is not None
        assert artifact.classification.roc_status == "available"
        assert artifact.classification.pr_status == "available"
        assert artifact.classification.roc_curve is not None
        assert artifact.classification.precision_recall_curve is not None
        assert artifact.classification.roc_curve.positive_label == "micro-average"


def test_flash_limit_marks_oversized_model_but_preserves_performance_result(tmp_path: Path) -> None:
    path = tmp_path / "flash.csv"
    rng = np.random.RandomState(31)
    x1 = rng.normal(size=72)
    x2 = rng.normal(size=72)
    pd.DataFrame({"x1": x1, "x2": x2, "target": (x1 > 0).astype(int)}).to_csv(path, index=False)
    config = _classification_config(path, ["logistic_regression"])
    config.resource_constraints.flash_limit_enabled = True
    config.resource_constraints.flash_limit_kb = 1

    result = run_config_with_artifacts(config, tmp_path / "flash.yaml").result

    assert result.status == "completed"
    assert [item.model_id for item in result.ranking] == ["logistic_regression"]
    assert result.best_model == "logistic_regression"
    evaluation = result.metrics["_deployment_constraints"]["flash_evaluations"]["logistic_regression"]
    assert evaluation["actual_flash_kb"] > 1
    assert evaluation["satisfied"] is False
    assert result.metrics["logistic_regression"]["deployment_status"] == "flash_limit_exceeded"
    assert "exceeds deployment limit" in result.metrics["logistic_regression"]["filter_reason"]


def test_ram_hard_limit_is_rejected_instead_of_using_false_measurement(tmp_path: Path) -> None:
    path = tmp_path / "ram.csv"
    rng = np.random.RandomState(32)
    x1 = rng.normal(size=36)
    x2 = rng.normal(size=36)
    pd.DataFrame({"x1": x1, "x2": x2, "target": (x1 > 0).astype(int)}).to_csv(path, index=False)
    config = _classification_config(path, ["logistic_regression"])
    config.resource_constraints.ram_limit_enabled = True
    config.resource_constraints.ram_limit_kb = 256

    with pytest.raises(ValueError, match="RAM hard limits"):
        run_config_with_artifacts(config, tmp_path / "ram.yaml")
