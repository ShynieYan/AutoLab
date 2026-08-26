import pytest
from fastapi import HTTPException

from app.api import routes_run
from app.automl.config_schema import ExperimentRunResult, ModelRankingItem
from app.evaluation.service import build_evaluation_artifact
from app.evaluation.store import default_evaluation_artifact_store
from app.results.context_store import default_results_context_store
from app.run.schemas import RunRecord, RunStatus
from app.run.store import default_run_store
from tests.analyst.factories import make_result
from tests.evaluation.factories import binary_oof, regression_oof


@pytest.fixture(autouse=True)
def isolated_default_stores(tmp_path):
    original_records = default_run_store._records
    original_artifacts = default_evaluation_artifact_store._artifacts
    original_generation = default_evaluation_artifact_store._generation_failures
    original_store_failures = default_evaluation_artifact_store._store_failures
    original_comparisons = default_evaluation_artifact_store._comparison_summaries
    original_loaded = default_evaluation_artifact_store._loaded_runs
    original_root = default_evaluation_artifact_store.root_dir
    original_contexts = default_results_context_store._contexts
    default_run_store._records = {}
    default_evaluation_artifact_store._artifacts = {}
    default_evaluation_artifact_store._generation_failures = {}
    default_evaluation_artifact_store._store_failures = {}
    default_evaluation_artifact_store._comparison_summaries = {}
    default_evaluation_artifact_store._loaded_runs = set()
    default_evaluation_artifact_store.root_dir = tmp_path / "artifacts"
    default_results_context_store._contexts = {}
    yield
    default_run_store._records = original_records
    default_evaluation_artifact_store._artifacts = original_artifacts
    default_evaluation_artifact_store._generation_failures = original_generation
    default_evaluation_artifact_store._store_failures = original_store_failures
    default_evaluation_artifact_store._comparison_summaries = original_comparisons
    default_evaluation_artifact_store._loaded_runs = original_loaded
    default_evaluation_artifact_store.root_dir = original_root
    default_results_context_store._contexts = original_contexts


def _add_run(run_id: str = "run-api", result: ExperimentRunResult = None) -> RunRecord:
    record = RunRecord(
        run_id=run_id,
        experiment_id="experiment-1",
        status=RunStatus.COMPLETED,
        result=result or make_result(),
    )
    default_run_store._records[run_id] = record
    return record


def _classification_artifact(model_id: str, detail_level: str):
    return build_evaluation_artifact(
        model_id, 1, "binary_classification", "stratified_k_fold", "macro_f1",
        binary_oof(), "predict_proba", detail_level=detail_level,
    )


def test_evaluation_route_returns_structured_404_for_missing_run_and_model() -> None:
    with pytest.raises(HTTPException) as missing_run:
        routes_run.get_run_evaluation_api("missing", "random_forest")
    assert missing_run.value.status_code == 404
    assert missing_run.value.detail["code"] == "run_not_found"

    _add_run()
    with pytest.raises(HTTPException) as missing_model:
        routes_run.get_run_evaluation_api("run-api", "not-a-run-model")
    assert missing_model.value.status_code == 404
    assert missing_model.value.detail["code"] == "model_not_found_for_run"

    with pytest.raises(HTTPException):
        routes_run.get_run_evaluation_api("run-api", "../../random_forest")


def test_run_model_without_artifact_returns_200_style_unavailable_response() -> None:
    _add_run()
    response = routes_run.get_run_evaluation_api("run-api", "random_forest")
    assert response.available is False
    assert response.reason == "artifact_not_available"
    assert response.artifact is None


def test_light_and_full_classification_artifacts_are_returned_complete() -> None:
    _add_run()
    full = _classification_artifact("random_forest", "full")
    light = _classification_artifact("logistic_regression", "light")
    default_evaluation_artifact_store.save_run_artifacts(
        "run-api", {"random_forest": full, "logistic_regression": light}, []
    )

    full_response = routes_run.get_run_evaluation_api("run-api", "random_forest")
    light_response = routes_run.get_run_evaluation_api("run-api", "logistic_regression")
    assert full_response.available is True
    assert full_response.artifact.detail_level == "full"
    assert full_response.artifact.classification.roc_curve is not None
    assert full_response.artifact.classification.precision_recall_curve is not None
    assert light_response.available is True
    assert light_response.artifact.detail_level == "light"
    assert light_response.artifact.classification.roc_curve is not None
    assert light_response.artifact.classification.precision_recall_curve is not None


def test_full_regression_artifact_returns_display_points() -> None:
    result = ExperimentRunResult(
        status="completed",
        experiment_id="regression",
        best_model="ridge",
        ranking=[ModelRankingItem(rank=1, model_id="ridge", score=0.1, metric="rmse", best_params={}, fit_time_sec=0.1)],
        metrics={"ridge": {"best_score": 0.1}},
    )
    _add_run(result=result)
    artifact = build_evaluation_artifact(
        "ridge", 1, "regression", "k_fold", "rmse", regression_oof(), detail_level="full"
    )
    default_evaluation_artifact_store.save_run_artifacts("run-api", {"ridge": artifact}, [])

    response = routes_run.get_run_evaluation_api("run-api", "ridge")
    assert response.available is True
    assert response.artifact.regression.points


def test_route_never_returns_artifact_from_another_run() -> None:
    _add_run("run-one")
    _add_run("run-two")
    artifact = _classification_artifact("random_forest", "full")
    default_evaluation_artifact_store.save_run_artifacts("run-two", {"random_forest": artifact}, [])

    response = routes_run.get_run_evaluation_api("run-one", "random_forest")
    assert response.available is False
    assert response.artifact is None


def test_existing_run_and_result_route_payloads_remain_unchanged() -> None:
    record = _add_run()
    result_payload = routes_run.get_run_result_api("run-api").model_dump(mode="json")
    run_payload = routes_run.get_run_api("run-api").model_dump(mode="json")

    assert result_payload == record.result.model_dump(mode="json")
    assert "evaluation_summary" not in result_payload
    assert set(run_payload) == {
        "run_id", "experiment_id", "status", "logs", "error", "compile_feedback",
        "plan_id", "plan_revision", "control_mode", "confirmed_at",
    }
    assert all(run_payload[field] is None for field in ("plan_id", "plan_revision", "control_mode", "confirmed_at"))


def test_existing_summary_route_adds_only_optional_unavailable_evaluation_field() -> None:
    record = _add_run()
    from tests.analyst.factories import make_plan

    default_results_context_store.set(record.run_id, make_plan())
    response = routes_run.get_run_summary_api(record.run_id)
    payload = response.model_dump(mode="json")

    assert set(payload) == {"run", "result", "analysis", "evaluation_summary", "experiment_source", "model_display_names", "model_comparison"}
    assert payload["experiment_source"] is None
    assert payload["result"] == record.result.model_dump(mode="json")
    assert payload["analysis"]["best_model"] == "random_forest"
    assert payload["evaluation_summary"]["available"] is False
    assert payload["evaluation_summary"]["unavailable_reason"] == "evaluation_artifact_not_generated"
    assert payload["model_comparison"] is None
