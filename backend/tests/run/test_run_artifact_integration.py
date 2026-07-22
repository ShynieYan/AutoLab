from pathlib import Path

from app.automl.execution_bundle import (
    ArtifactGenerationFailure,
    ExperimentExecutionBundle,
)
from app.evaluation.service import build_evaluation_artifact
from app.evaluation.store import (
    ArtifactStoreFailure,
    InMemoryEvaluationArtifactStore,
)
from app.run import service
from app.run.schemas import RunStatus
from app.run.store import InMemoryRunStore
from tests.analyst.factories import make_plan, make_result
from tests.evaluation.factories import binary_oof


def _artifact(model_id: str, detail_level: str):
    return build_evaluation_artifact(
        model_id, 1, "binary_classification", "stratified_k_fold", "macro_f1",
        binary_oof(), "predict_proba", detail_level=detail_level,
    )


def _bundle(with_artifacts: bool = True, with_generation_failure: bool = False):
    artifacts = {
        "random_forest": _artifact("random_forest", "full"),
        "logistic_regression": _artifact("logistic_regression", "light"),
    } if with_artifacts else {}
    failures = [
        ArtifactGenerationFailure(model_id="unavailable_model", trial_id=1, message="injected generation failure")
    ] if with_generation_failure else []
    return ExperimentExecutionBundle(
        result=make_result(), artifacts=artifacts, artifact_failures=failures
    )


def _record(run_store: InMemoryRunStore):
    assert len(run_store._records) == 1
    return next(iter(run_store._records.values()))


def test_run_service_uses_bundle_and_keeps_run_record_result_compatible(tmp_path: Path, monkeypatch) -> None:
    run_store = InMemoryRunStore(tmp_path)
    artifact_store = InMemoryEvaluationArtifactStore()
    expected_bundle = _bundle()
    calls = []

    def execute_bundle(path: str):
        calls.append(path)
        return expected_bundle

    monkeypatch.setattr(service, "run_experiment_with_artifacts", execute_bundle)
    result = service.start_run(make_plan(), store=run_store, artifact_store=artifact_store)
    record = _record(run_store)

    assert calls and calls[0].endswith("experiment.yaml")
    assert result == expected_bundle.result
    assert record.result == expected_bundle.result
    assert record.status == RunStatus.COMPLETED
    assert record.result.failed_models == expected_bundle.result.failed_models
    assert set(record.model_dump()) == {
        "run_id", "experiment_id", "status", "experiment_yaml_path", "validation",
        "compile_feedback", "result", "error", "logs", "created_at", "updated_at",
            "plan_id", "plan_revision", "control_mode", "confirmed_at",
            "confirmed_plan_snapshot", "experiment_plan_snapshot", "experiment_metadata",
            "created_time",
                "timeline_events",
                    "execution_mode",
                    "reproduction_of_run_id",
                    "reproducibility",
                }
    saved = artifact_store.get_run_artifacts(record.run_id)
    assert saved["random_forest"].detail_level == "full"
    assert saved["logistic_regression"].detail_level == "light"


def test_bundle_generation_failures_are_saved_without_changing_result(tmp_path: Path, monkeypatch) -> None:
    run_store = InMemoryRunStore(tmp_path)
    artifact_store = InMemoryEvaluationArtifactStore()
    expected_bundle = _bundle(with_generation_failure=True)
    monkeypatch.setattr(service, "run_experiment_with_artifacts", lambda path: expected_bundle)

    result = service.start_run(make_plan(), store=run_store, artifact_store=artifact_store)
    record = _record(run_store)

    assert result.status == "completed"
    assert record.status == RunStatus.COMPLETED
    assert record.result.failed_models == []
    assert artifact_store.get_artifact_failures(record.run_id) == expected_bundle.artifact_failures


def test_per_model_store_failure_keeps_result_and_other_artifact(tmp_path: Path, monkeypatch) -> None:
    class PartiallyFailingStore(InMemoryEvaluationArtifactStore):
        def _serialize_artifact(self, model_id, artifact):
            if model_id == "logistic_regression":
                raise RuntimeError("injected model store failure")
            return super()._serialize_artifact(model_id, artifact)

    run_store = InMemoryRunStore(tmp_path)
    artifact_store = PartiallyFailingStore()
    expected_bundle = _bundle()
    monkeypatch.setattr(service, "run_experiment_with_artifacts", lambda path: expected_bundle)

    result = service.start_run(make_plan(), store=run_store, artifact_store=artifact_store)
    record = _record(run_store)

    assert result == expected_bundle.result
    assert record.status == RunStatus.COMPLETED
    assert record.result.failed_models == []
    assert artifact_store.get_model_artifact(record.run_id, "random_forest") is not None
    assert artifact_store.get_model_artifact(record.run_id, "logistic_regression") is None
    assert artifact_store.get_store_failures(record.run_id)[0].model_id == "logistic_regression"


def test_whole_store_failure_is_recorded_but_does_not_fail_run(tmp_path: Path, monkeypatch) -> None:
    class FailingStore(InMemoryEvaluationArtifactStore):
        def save_run_artifacts(self, run_id, artifacts, failures):
            raise RuntimeError("injected store failure")

    run_store = InMemoryRunStore(tmp_path)
    artifact_store = FailingStore()
    expected_bundle = _bundle()
    monkeypatch.setattr(service, "run_experiment_with_artifacts", lambda path: expected_bundle)

    result = service.start_run(make_plan(), store=run_store, artifact_store=artifact_store)
    record = _record(run_store)

    assert result == expected_bundle.result
    assert record.status == RunStatus.COMPLETED
    assert record.result.failed_models == []
    failure = artifact_store.get_store_failures(record.run_id)[0]
    assert failure.code == "EVALUATION_ARTIFACT_STORE_FAILED"
    assert failure.model_id is None


def test_store_status_record_failure_is_also_safely_ignored(tmp_path: Path, monkeypatch) -> None:
    class FullyFailingStore(InMemoryEvaluationArtifactStore):
        def save_run_artifacts(self, run_id, artifacts, failures):
            raise RuntimeError("injected store failure")

        def record_store_failure(self, failure: ArtifactStoreFailure):
            raise RuntimeError("injected status failure")

    run_store = InMemoryRunStore(tmp_path)
    expected_bundle = _bundle()
    monkeypatch.setattr(service, "run_experiment_with_artifacts", lambda path: expected_bundle)

    result = service.start_run(make_plan(), store=run_store, artifact_store=FullyFailingStore())
    record = _record(run_store)

    assert result == expected_bundle.result
    assert record.status == RunStatus.COMPLETED
    assert record.result is not None


def test_result_only_bundle_and_historical_run_have_unavailable_artifacts(tmp_path: Path, monkeypatch) -> None:
    run_store = InMemoryRunStore(tmp_path)
    artifact_store = InMemoryEvaluationArtifactStore()
    expected_bundle = _bundle(with_artifacts=False)
    monkeypatch.setattr(service, "run_experiment_with_artifacts", lambda path: expected_bundle)

    result = service.start_run(make_plan(), store=run_store, artifact_store=artifact_store)
    record = _record(run_store)

    assert result.status == "completed"
    assert record.result == expected_bundle.result
    assert artifact_store.get_model_artifact(record.run_id, "random_forest") is None
    assert artifact_store.get_status(record.run_id).available_models == []

    historical_store = InMemoryRunStore(tmp_path / "historical")
    historical = historical_store.create_run("old-experiment")
    historical_store.set_result(historical.run_id, make_result())
    assert historical_store.get_run(historical.run_id).result is not None
    assert artifact_store.get_status(historical.run_id).available_models == []
