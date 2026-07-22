import json
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from platform import platform, python_version
from typing import Any, Optional
import yaml

from app.run.schemas import RunReproducibilityEvidence


def canonical_sha256(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return sha256(payload.encode("utf-8")).hexdigest()


def file_sha256(path: Optional[Path]) -> Optional[str]:
    if path is None or not path.is_file():
        return None
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def runtime_environment() -> dict[str, str]:
    values = {"python": python_version(), "platform": platform()}
    for package in ("numpy", "pandas", "scikit-learn", "xgboost"):
        try:
            values[package] = version(package)
        except PackageNotFoundError:
            values[package] = "not_installed"
    return values


def build_run_evidence(plan, config, yaml_text: str) -> RunReproducibilityEvidence:
    source = Path(plan.source_path) if plan.source_path else None
    dataset_hash = file_sha256(source)
    validation_definition = {
        "dataset_sha256": dataset_hash,
        "random_seed": config.experiment.random_seed,
        "validation": config.validation.model_dump(mode="json"),
        "rows": config.dataset.rows,
    }
    limitations = ["Split fingerprint records the deterministic split definition, not materialized row indices."]
    if dataset_hash is None:
        limitations.insert(0, "Dataset source file was unavailable when reproducibility evidence was recorded.")
    return RunReproducibilityEvidence(
        evidence_status="complete" if dataset_hash else "evidence_insufficient",
        dataset_sha256=dataset_hash,
        confirmed_plan_sha256=canonical_sha256(plan.model_dump(mode="json")),
        compiled_yaml_sha256=canonical_sha256(yaml.safe_load(yaml_text)),
        random_seed=config.experiment.random_seed,
        split_fingerprint=canonical_sha256(validation_definition),
        model_capability_snapshot={
            "compiled_models": [item.id for item in config.models if item.enabled],
            "task_type": config.task.type, "search_budget": config.search_space.budget,
        },
        runtime_environment=runtime_environment(), limitations=limitations,
    )
