"""Runner OOF Evaluation integration tests."""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from app.automl import runner
from app.automl.config_schema import (
    DataBlock,
    DatasetBlock,
    ExperimentBlock,
    ExperimentConfig,
    MetricBlock,
    ModelBlock,
    ProvenanceBlock,
    SearchSpaceBlock,
    TaskBlock,
    ValidationBlock,
)


def _classification_config(csv_path: Path, model_ids: list[str], subtype: str = "binary") -> ExperimentConfig:
    return ExperimentConfig(
        experiment=ExperimentBlock(name="classification-test", dataset_id="dataset", random_seed=17),
        dataset=DatasetBlock(filename=csv_path.name, source_path=str(csv_path), rows=36, columns=3),
        data=DataBlock(target="target", features=["x1", "x2"]),
        task=TaskBlock(type="classification", subtype=subtype),
        metric=MetricBlock(primary="macro_f1", direction="maximize"),
        validation=ValidationBlock(strategy="stratified_k_fold", n_splits=3, shuffle=True),
        models=[ModelBlock(id=model_id, search_space="default") for model_id in model_ids],
        search_space=SearchSpaceBlock(budget="quick", size="small"),
        provenance=ProvenanceBlock(planner_source="test", experiment_plan_schema_version="1", validation_status="valid"),
    )


def _regression_config(csv_path: Path, model_ids: list[str]) -> ExperimentConfig:
    return ExperimentConfig(
        experiment=ExperimentBlock(name="regression-test", dataset_id="dataset", random_seed=23),
        dataset=DatasetBlock(filename=csv_path.name, source_path=str(csv_path), rows=1602, columns=3),
        data=DataBlock(target="target", features=["x1", "x2"]),
        task=TaskBlock(type="regression"),
        metric=MetricBlock(primary="rmse", direction="minimize"),
        validation=ValidationBlock(strategy="k_fold", n_splits=3, shuffle=True),
        models=[ModelBlock(id=model_id, search_space="default") for model_id in model_ids],
        search_space=SearchSpaceBlock(budget="quick", size="small"),
        provenance=ProvenanceBlock(planner_source="test", experiment_plan_schema_version="1", validation_status="valid"),
    )


def _write_binary_csv(path: Path) -> None:
    values = np.arange(36, dtype=float)
    pd.DataFrame({"x1": values, "x2": values % 5, "target": (values % 2).astype(int)}).to_csv(path, index=False)


def _write_multiclass_csv(path: Path) -> None:
    values = np.arange(36, dtype=float)
    pd.DataFrame({"x1": values, "x2": values % 7, "target": np.asarray(["a", "b", "c"] * 12)}).to_csv(path, index=False)


def _write_regression_csv(path: Path) -> None:
    values = np.arange(1602, dtype=float)
    pd.DataFrame({"x1": values, "x2": values % 11, "target": values * 1.5 - 4}).to_csv(path, index=False)


def test_xlsx_dataset_runs_through_the_same_training_pipeline(tmp_path: Path) -> None:
    path = tmp_path / "binary.xlsx"
    values = np.arange(36, dtype=float)
    pd.DataFrame({"x1": values, "x2": values % 5, "target": (values % 2).astype(int)}).to_excel(path, index=False)
    bundle = runner.run_config_with_artifacts(
        _classification_config(path, ["logistic_regression"]),
        tmp_path / "experiment.yaml",
    )
    assert bundle.result.status == "completed"
    assert bundle.artifacts["logistic_regression"].prediction_coverage.complete_oof is True


def test_old_runner_entry_returns_unchanged_result_and_bundle_has_best_trial_oof(tmp_path: Path, monkeypatch) -> None:
    csv_path = tmp_path / "binary.csv"
    _write_binary_csv(csv_path)
    config = _classification_config(csv_path, ["logistic_regression", "random_forest"])

    class DeterministicClock:
        def __init__(self) -> None:
            self.value = 0

        def perf_counter(self) -> float:
            self.value += 1
            return float(self.value)

    monkeypatch.setattr(runner, "time", DeterministicClock())
    legacy_result = runner.run_config(config, tmp_path / "experiment.yaml")
    monkeypatch.setattr(runner, "time", DeterministicClock())
    bundle = runner.run_config_with_artifacts(config, tmp_path / "experiment.yaml")

    assert legacy_result == bundle.result
    assert set(bundle.result.model_dump()) == {"status", "experiment_id", "best_model", "ranking", "metrics", "failed_models", "logs"}
    assert set(bundle.artifacts) == {"logistic_regression", "random_forest"}
    assert bundle.artifacts[bundle.result.best_model].detail_level == "full"
    for model_id, artifact in bundle.artifacts.items():
        if model_id != bundle.result.best_model:
            assert artifact.detail_level == "light"
            assert artifact.classification is not None
            assert artifact.classification.roc_curve is not None
            assert artifact.classification.precision_recall_curve is not None
            assert artifact.classification.roc_status == "available"
        trial = bundle.result.metrics[model_id]["trials"][int(artifact.trial_id) - 1]
        assert trial["params"] == bundle.result.metrics[model_id]["best_params"]
        assert artifact.prediction_coverage.complete_oof is True
        assert artifact.prediction_coverage.predicted_count == 36
        assert artifact.resources.inference_status == "available"
        assert artifact.resources.inference_benchmark_samples == 1
        assert artifact.resources.inference_benchmark_repeats == 50
        assert artifact.resources.inference_latency_median_ms >= 0
        assert artifact.resources.inference_latency_p95_ms >= artifact.resources.inference_latency_median_ms
    serialized = bundle.model_dump(mode="json")
    assert "best_oof" not in str(serialized)
    assert "pipeline" not in str(serialized).lower()


def test_multiclass_runner_builds_real_confusion_matrix_and_micro_average_curves(tmp_path: Path) -> None:
    csv_path = tmp_path / "multiclass.csv"
    _write_multiclass_csv(csv_path)
    bundle = runner.run_config_with_artifacts(
        _classification_config(csv_path, ["logistic_regression"], subtype="multiclass"),
        tmp_path / "experiment.yaml",
    )

    artifact = bundle.artifacts["logistic_regression"]
    assert artifact.task_type == "multiclass_classification"
    assert artifact.classification is not None
    assert artifact.classification.labels == ["a", "b", "c"]
    assert sum(map(sum, artifact.classification.confusion_matrix.matrix)) == 36
    assert artifact.classification.roc_curve is not None
    assert artifact.classification.precision_recall_curve is not None
    assert artifact.classification.roc_curve.positive_label == "micro-average"
    assert artifact.classification.roc_status == "available"


def test_binary_string_labels_use_model_class_order_for_positive_class(tmp_path: Path) -> None:
    csv_path = tmp_path / "binary-strings.csv"
    values = np.arange(36, dtype=float)
    pd.DataFrame({
        "x1": values,
        "x2": values % 5,
        "target": np.asarray(["control", "case"] * 18),
    }).to_csv(csv_path, index=False)
    bundle = runner.run_config_with_artifacts(
        _classification_config(csv_path, ["logistic_regression"]),
        tmp_path / "experiment.yaml",
    )

    artifact = bundle.artifacts["logistic_regression"]
    assert artifact.classification is not None
    assert artifact.classification.positive_label is not None
    assert artifact.classification.positive_label_source == "model_class_order"
    assert artifact.classification.roc_auc is not None
    assert artifact.classification.pr_auc is not None
    assert artifact.classification.roc_curve is not None


def test_regression_global_best_full_points_are_capped_and_other_model_is_light(tmp_path: Path) -> None:
    csv_path = tmp_path / "regression.csv"
    _write_regression_csv(csv_path)
    bundle = runner.run_config_with_artifacts(
        _regression_config(csv_path, ["ridge", "random_forest_regressor"]),
        tmp_path / "experiment.yaml",
    )

    assert set(bundle.artifacts) == {"ridge", "random_forest_regressor"}
    best = bundle.artifacts[bundle.result.best_model]
    assert best.detail_level == "full"
    assert best.regression is not None
    assert len(best.regression.points) == 1500
    assert best.regression.sample_metadata.original_count == 1602
    assert all(best.scalar_metrics[name] is not None for name in ("mae", "mse", "rmse", "r2"))
    assert all(point.residual == point.true_value - point.predicted_value for point in best.regression.points)
    assert best.residual_summary is not None
    assert best.learning_curve.status == "available"
    assert best.permutation_importance.status == "available"
    for model_id, artifact in bundle.artifacts.items():
        if model_id != bundle.result.best_model:
            assert artifact.detail_level == "light"
            assert artifact.regression is not None
            assert artifact.regression.points
            assert len(artifact.regression.points) <= 300


def test_score_extraction_failure_does_not_fail_training(tmp_path: Path, monkeypatch) -> None:
    csv_path = tmp_path / "binary.csv"
    _write_binary_csv(csv_path)

    def fail_score_extraction(*args, **kwargs):
        raise RuntimeError("injected score failure")

    monkeypatch.setattr(runner, "_extract_classification_score", fail_score_extraction)
    bundle = runner.run_config_with_artifacts(
        _classification_config(csv_path, ["logistic_regression"]),
        tmp_path / "experiment.yaml",
    )

    assert bundle.result.status == "completed"
    assert bundle.result.failed_models == []
    artifact = bundle.artifacts["logistic_regression"]
    warning_codes = {warning.code for warning in artifact.warnings}
    assert "CLASSIFICATION_SCORE_EXTRACTION_FAILED" in warning_codes
    assert artifact.classification is not None
    assert artifact.classification.confusion_matrix.matrix
    assert artifact.classification.roc_curve is None


def test_predict_proba_failure_falls_back_to_decision_function(tmp_path: Path, monkeypatch) -> None:
    csv_path = tmp_path / "binary.csv"
    _write_binary_csv(csv_path)

    def fail_predict_proba(*args, **kwargs):
        raise RuntimeError("injected probability failure")

    monkeypatch.setattr(Pipeline, "predict_proba", fail_predict_proba)
    bundle = runner.run_config_with_artifacts(
        _classification_config(csv_path, ["logistic_regression"]),
        tmp_path / "experiment.yaml",
    )

    assert bundle.result.status == "completed"
    artifact = bundle.artifacts["logistic_regression"]
    assert artifact.classification is not None
    assert artifact.classification.score_source == "decision_function"
    assert artifact.classification.roc_curve is not None
    assert "PREDICT_PROBA_FAILED" in {warning.code for warning in artifact.warnings}


def test_artifact_failure_is_isolated_from_models_and_ranking(tmp_path: Path, monkeypatch) -> None:
    csv_path = tmp_path / "binary.csv"
    _write_binary_csv(csv_path)
    real_builder = runner.build_evaluation_artifact

    def selectively_fail(*args, **kwargs):
        if kwargs["model_id"] == "logistic_regression":
            raise RuntimeError("injected artifact failure")
        return real_builder(*args, **kwargs)

    monkeypatch.setattr(runner, "build_evaluation_artifact", selectively_fail)
    bundle = runner.run_config_with_artifacts(
        _classification_config(csv_path, ["logistic_regression", "random_forest"]),
        tmp_path / "experiment.yaml",
    )

    assert bundle.result.status == "completed"
    assert bundle.result.failed_models == []
    assert {item.model_id for item in bundle.result.ranking} == {"logistic_regression", "random_forest"}
    assert "logistic_regression" not in bundle.artifacts
    assert "random_forest" in bundle.artifacts
    assert bundle.artifact_failures
    assert all(failure.code == "EVALUATION_ARTIFACT_GENERATION_FAILED" for failure in bundle.artifact_failures)
