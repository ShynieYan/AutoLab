from pathlib import Path

import yaml

from app.automl.config_schema import ExperimentConfig, ExperimentRunResult
from app.automl.execution_bundle import ExperimentExecutionBundle
from app.automl.runner import run_config_with_artifacts


def run_experiment(config_path: str) -> ExperimentRunResult:
    return run_experiment_with_artifacts(config_path).result


def run_experiment_with_artifacts(config_path: str) -> ExperimentExecutionBundle:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"experiment.yaml does not exist: {path}")

    with path.open("r", encoding="utf-8") as file:
        raw_config = yaml.safe_load(file)

    if raw_config is None:
        raise ValueError(f"experiment.yaml is empty: {path}")

    config = ExperimentConfig.model_validate(raw_config)
    return run_config_with_artifacts(config, path)
