from pathlib import Path

import yaml

from app.automl import engine
from app.automl.config_schema import ExperimentRunResult
from app.automl.execution_bundle import ExperimentExecutionBundle
from tests.automl.test_runner_evaluation_integration import _classification_config, _write_binary_csv


def test_engine_exposes_internal_bundle_while_legacy_entry_returns_result(tmp_path: Path) -> None:
    csv_path = tmp_path / "binary.csv"
    config_path = tmp_path / "experiment.yaml"
    _write_binary_csv(csv_path)
    config = _classification_config(csv_path, ["logistic_regression"])
    config_path.write_text(yaml.safe_dump(config.model_dump(mode="json")), encoding="utf-8")

    bundle = engine.run_experiment_with_artifacts(str(config_path))
    result = engine.run_experiment(str(config_path))

    assert isinstance(bundle, ExperimentExecutionBundle)
    assert isinstance(result, ExperimentRunResult)
    assert result.best_model == bundle.result.best_model
    assert result.metrics == bundle.result.metrics
    assert "logistic_regression" in bundle.artifacts

