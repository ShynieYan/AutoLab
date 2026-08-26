from pathlib import Path
import json

import numpy as np
import pandas as pd
import pytest

from app.automl.model_registry import get_model_spec
from app.automl.runner import run_config_with_artifacts
from app.automl.validation import build_splitter
from app.planner.plan_compiler import compile_plan
from app.planner.schemas import ValidationResult, ValidationSummary
from tests.automl.test_runner_evaluation_integration import _classification_config, _regression_config
from tests.planner.factories import make_plan


def test_group_k_fold_keeps_subjects_isolated_and_compiler_does_not_downgrade(tmp_path: Path) -> None:
    path = tmp_path / "group.csv"
    subjects = np.repeat([f"subject_{index}" for index in range(12)], 3)
    values = np.arange(len(subjects), dtype=float)
    pd.DataFrame({"x1": values, "x2": values % 5, "subject_id": subjects, "target": np.asarray(["case", "control", "case"] * 12)}).to_csv(path, index=False)
    config = _classification_config(path, ["decision_tree_classifier"])
    config.data.group = "subject_id"
    config.validation.strategy = "group_k_fold"
    config.validation.group_column = "subject_id"
    config.validation.n_splits = 3
    groups = pd.Series(subjects)
    for train, test in build_splitter(config).split(pd.DataFrame({"x": values}), pd.Series(values % 2), groups):
        assert set(groups.iloc[train]).isdisjoint(set(groups.iloc[test]))

    bundle = run_config_with_artifacts(config, tmp_path / "group.yaml")
    result = bundle.result
    assert result.status == "completed"
    assert not result.failed_models
    assert bundle.artifacts[result.best_model].learning_curve.status == "available"
    assert "subject_id" not in {item.feature_name for item in bundle.artifacts[result.best_model].permutation_importance.items}

    plan = make_plan()
    plan.validation.strategy = "group_k_fold"
    plan.validation.group_column = "subject_id"
    plan.group_column = "subject_id"
    compiled = compile_plan(plan, ValidationResult(status="pass", summary=ValidationSummary(can_compile=True, error_count=0, warning_count=0)))
    assert compiled.config.validation.strategy == "group_k_fold"
    assert compiled.config.validation.group_column == "subject_id"
    assert compiled.feedback.validation_adjustments == []


def test_multiclass_string_labels_are_encoded_for_training_and_restored_in_results(tmp_path: Path) -> None:
    path = tmp_path / "iris-like.csv"
    rng = np.random.RandomState(42)
    labels = np.asarray(["Iris-setosa", "Iris-versicolor", "Iris-virginica"] * 24)
    pd.DataFrame({"x1": rng.normal(size=72), "x2": rng.normal(size=72), "target": labels}).to_csv(path, index=False)
    models = ["logistic_regression", "decision_tree_classifier"]
    if get_model_spec("xgboost_classifier", "classification").available:
        models.append("xgboost_classifier")
    bundle = run_config_with_artifacts(_classification_config(path, models, subtype="multiclass"), tmp_path / "iris.yaml")
    assert {item.model_id for item in bundle.result.ranking} == set(models)
    assert not bundle.result.failed_models
    assert bundle.result.metrics["_label_mapping"]["encoded_to_original"] == {
        "0": "Iris-setosa", "1": "Iris-versicolor", "2": "Iris-virginica"
    }
    artifact = bundle.artifacts[bundle.result.best_model]
    assert artifact.classification is not None
    assert set(artifact.classification.labels) == set(labels)
    assert set(artifact.classification.confusion_matrix.labels) == set(labels)


def test_xgboost_accepts_string_multiclass_target(tmp_path: Path) -> None:
    if not get_model_spec("xgboost_classifier", "classification").available:
        pytest.skip("xgboost is not installed")
    path = tmp_path / "xgboost-iris.csv"
    rng = np.random.RandomState(7)
    labels = np.asarray(["setosa", "versicolor", "virginica"] * 20)
    pd.DataFrame({"x1": rng.normal(size=60), "x2": rng.normal(size=60), "target": labels}).to_csv(path, index=False)
    result = run_config_with_artifacts(_classification_config(path, ["xgboost_classifier"], subtype="multiclass"), tmp_path / "xgb.yaml").result
    assert [item.model_id for item in result.ranking] == ["xgboost_classifier"]
    assert not result.failed_models


def test_leave_one_group_out_classification_runs_every_group_and_restores_labels(tmp_path: Path) -> None:
    path = tmp_path / "logo-classification.csv"
    groups = np.repeat([f"patient_{index}" for index in range(6)], 4)
    labels = np.tile(["case", "control", "case", "control"], 6)
    values = np.arange(len(groups), dtype=float)
    pd.DataFrame({"x1": values, "x2": values % 3, "patient_id": groups, "target": labels}).to_csv(path, index=False)
    config = _classification_config(path, ["logistic_regression"])
    config.data.group = "patient_id"
    config.validation.strategy = "leave_one_group_out"
    config.validation.group_column = "patient_id"
    config.data.features.append("patient_id")  # Engine must enforce exclusion even for a malformed direct config.

    bundle = run_config_with_artifacts(config, tmp_path / "logo-classification.yaml")

    assert bundle.result.status == "completed"
    assert bundle.result.metrics["_validation"]["fold_count"] == 6
    assert len(bundle.result.metrics["logistic_regression"]["best_fold_scores"]) == 6
    assert set(bundle.artifacts["logistic_regression"].classification.labels) == {"case", "control"}
    assert bundle.artifacts["logistic_regression"].learning_curve.status == "available"
    assert "patient_id" not in {item.feature_name for item in bundle.artifacts["logistic_regression"].permutation_importance.items}
    schema = json.loads(Path(bundle.result.metrics["_final_model_artifact"]["schema_path"]).read_text(encoding="utf-8"))
    assert "patient_id" not in {item["name"] for item in schema["features"]}


def test_leave_one_group_out_regression_runs_every_group(tmp_path: Path) -> None:
    path = tmp_path / "logo-regression.csv"
    groups = np.repeat([f"subject_{index}" for index in range(5)], 4)
    values = np.arange(len(groups), dtype=float)
    pd.DataFrame({"x1": values, "x2": values % 4, "subject_id": groups, "target": values * 1.2}).to_csv(path, index=False)
    config = _regression_config(path, ["ridge"])
    config.data.group = "subject_id"
    config.validation.strategy = "leave_one_group_out"
    config.validation.group_column = "subject_id"

    bundle = run_config_with_artifacts(config, tmp_path / "logo-regression.yaml")
    result = bundle.result

    assert result.status == "completed"
    assert result.metrics["_validation"]["fold_count"] == 5
    assert len(result.metrics["ridge"]["best_fold_scores"]) == 5
    assert bundle.artifacts["ridge"].learning_curve.status == "available"
    assert bundle.artifacts["ridge"].residual_summary is not None
    assert "subject_id" not in {item.feature_name for item in bundle.artifacts["ridge"].permutation_importance.items}

    plan = make_plan()
    plan.task.task_type = "regression"
    plan.metric.primary = "rmse"
    plan.models.included = [plan.models.included[0].model_copy(update={"id": "ridge", "display_name": "Ridge"})]
    plan.validation.strategy = "leave_one_group_out"
    plan.validation.group_column = "subject_id"
    plan.group_column = "subject_id"
    compiled = compile_plan(plan, ValidationResult(status="pass", summary=ValidationSummary(can_compile=True, error_count=0, warning_count=0)))
    assert compiled.config.validation.strategy == "leave_one_group_out"
    assert compiled.config.validation.group_column == "subject_id"
    assert compiled.feedback.validation_adjustments == []


def test_leave_one_group_out_blocks_classification_fold_with_one_training_class(tmp_path: Path) -> None:
    path = tmp_path / "invalid-logo.csv"
    pd.DataFrame({
        "x1": [1, 2, 3, 4], "x2": [0, 0, 1, 1],
        "patient_id": ["only_cases", "only_cases", "only_controls", "only_controls"],
        "target": ["case", "case", "control", "control"],
    }).to_csv(path, index=False)
    config = _classification_config(path, ["logistic_regression"])
    config.data.group = "patient_id"
    config.validation.strategy = "leave_one_group_out"
    config.validation.group_column = "patient_id"

    with pytest.raises(ValueError, match="训练折类别不足"):
        run_config_with_artifacts(config, tmp_path / "invalid-logo.yaml")
