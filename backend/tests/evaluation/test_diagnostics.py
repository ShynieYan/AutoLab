from pathlib import Path

import numpy as np
import pandas as pd

from app.automl import runner
from app.evaluation import diagnostics
from tests.automl.test_runner_evaluation_integration import _classification_config, _write_binary_csv


def test_best_model_gets_learning_curve_and_permutation_importance(tmp_path: Path):
    csv_path = tmp_path / "binary.csv"
    _write_binary_csv(csv_path)
    bundle = runner.run_config_with_artifacts(
        _classification_config(csv_path, ["logistic_regression", "random_forest"]),
        tmp_path / "experiment.yaml",
    )
    best = bundle.artifacts[bundle.result.best_model]
    other = next(artifact for model_id, artifact in bundle.artifacts.items() if model_id != bundle.result.best_model)
    assert best.learning_curve.status == "available"
    assert [round(point.train_fraction, 1) for point in best.learning_curve.points][-1] == 1.0
    assert best.permutation_importance.status == "available"
    assert {item.feature_name for item in best.permutation_importance.items} == {"x1", "x2"}
    assert other.learning_curve.status == "not_generated"
    assert other.permutation_importance.status == "not_generated"
    assert other.learning_curve.unavailable_reason == "not_requested_for_this_model"
    assert bundle.comparison_summary.best_model_id == bundle.result.best_model


def test_diagnostic_failure_isolated_from_run_and_best_model(tmp_path: Path, monkeypatch):
    csv_path = tmp_path / "binary.csv"
    _write_binary_csv(csv_path)
    monkeypatch.setattr(runner, "build_best_model_diagnostics", lambda **kwargs: (_ for _ in ()).throw(RuntimeError("diagnostic failed")))
    bundle = runner.run_config_with_artifacts(
        _classification_config(csv_path, ["logistic_regression"]),
        tmp_path / "experiment.yaml",
    )
    assert bundle.result.status == "completed" and bundle.result.best_model == "logistic_regression"
    artifact = bundle.artifacts["logistic_regression"]
    assert artifact.learning_curve.status == "generation_failed"
    assert artifact.permutation_importance.status == "generation_failed"


def test_permutation_failure_does_not_hide_learning_curve(tmp_path: Path, monkeypatch):
    csv_path = tmp_path / "binary.csv"
    _write_binary_csv(csv_path)
    monkeypatch.setattr(diagnostics, "_permutation_importance", lambda *args: (_ for _ in ()).throw(RuntimeError("importance failed")))
    bundle = runner.run_config_with_artifacts(
        _classification_config(csv_path, ["logistic_regression"]),
        tmp_path / "experiment.yaml",
    )
    artifact = bundle.artifacts["logistic_regression"]
    assert artifact.learning_curve.status == "available"
    assert artifact.permutation_importance.status == "generation_failed"


def test_group_subsampling_preserves_whole_groups_and_rare_classes():
    y = pd.Series([0, 0, 1, 1, 0, 1, 0, 1])
    groups = pd.Series(["a", "a", "b", "b", "c", "c", "d", "d"])
    subset = diagnostics._training_subset(np.arange(8), 0.5, y, groups, True, "classification", 42)
    selected_groups = set(groups.iloc[subset])
    for group in selected_groups:
        assert set(np.flatnonzero(groups.to_numpy() == group)).issubset(set(subset))
    stratified = diagnostics._training_subset(np.arange(8), 0.2, y, None, False, "classification", 42)
    assert set(y.iloc[stratified]) == {0, 1}
