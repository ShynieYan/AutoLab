from app.automl.execution_bundle import ArtifactGenerationFailure
from app.evaluation.artifact_service import (
    get_artifact_status,
    get_model_artifact,
    list_model_artifacts,
    to_evaluation_summary,
)
from app.evaluation.service import build_evaluation_artifact
from app.evaluation.store import (
    ArtifactStoreFailure,
    InMemoryEvaluationArtifactStore,
)
from tests.evaluation.factories import binary_oof, regression_oof


def _classification_artifact(model_id: str, detail_level: str = "full"):
    return build_evaluation_artifact(
        model_id, 1, "binary_classification", "stratified_k_fold", "f1",
        binary_oof(), "predict_proba", detail_level=detail_level,
    )


def test_store_saves_multiple_models_isolates_runs_and_returns_copies() -> None:
    store = InMemoryEvaluationArtifactStore()
    logistic = _classification_artifact("logistic_regression", "full")
    forest = _classification_artifact("random_forest", "light")
    store.save_run_artifacts("run-1", {"logistic_regression": logistic, "random_forest": forest}, [])
    store.save_run_artifacts("run-2", {"logistic_regression": logistic}, [])

    logistic.scalar_metrics["accuracy"] = 0.0
    stored = store.get_model_artifact("run-1", "logistic_regression")
    assert stored is not None
    assert stored.scalar_metrics["accuracy"] != 0.0
    stored.scalar_metrics["accuracy"] = 0.25
    assert store.get_model_artifact("run-1", "logistic_regression").scalar_metrics["accuracy"] != 0.25
    assert set(store.get_run_artifacts("run-1")) == {"logistic_regression", "random_forest"}
    assert set(store.get_run_artifacts("run-2")) == {"logistic_regression"}


def test_store_replaces_same_run_model_and_handles_missing_and_delete() -> None:
    store = InMemoryEvaluationArtifactStore()
    first = _classification_artifact("logistic_regression", "light")
    replacement = _classification_artifact("logistic_regression", "full")
    store.save_run_artifacts("run-1", {"logistic_regression": first}, [])
    store.save_run_artifacts("run-1", {"logistic_regression": replacement}, [])

    assert store.get_model_artifact("run-1", "logistic_regression").detail_level == "full"
    assert store.get_model_artifact("missing", "logistic_regression") is None
    assert store.get_model_artifact("run-1", "missing") is None
    assert store.get_run_artifacts("missing") == {}
    store.delete_run_artifacts("run-1")
    assert store.get_run_artifacts("run-1") == {}
    assert store.get_status("run-1").available_models == []


def test_generation_and_store_failures_are_structured_and_copied() -> None:
    store = InMemoryEvaluationArtifactStore()
    generation = ArtifactGenerationFailure(model_id="random_forest", trial_id=2, message="generation failed")
    store.save_run_artifacts("run-1", {}, [generation])
    store.record_store_failure(ArtifactStoreFailure(run_id="run-1", model_id="ridge", message="store failed"))

    status = get_artifact_status("run-1", store)
    assert status.generation_failures == [generation]
    assert status.store_failures[0].code == "EVALUATION_ARTIFACT_STORE_FAILED"
    status.store_failures[0].message = "changed"
    assert store.get_store_failures("run-1")[0].message == "store failed"


def test_one_invalid_model_does_not_prevent_other_artifacts_from_saving() -> None:
    store = InMemoryEvaluationArtifactStore()
    valid = _classification_artifact("random_forest", "full")
    mismatched = _classification_artifact("logistic_regression", "light")
    store.save_run_artifacts(
        "run-1",
        {"random_forest": valid, "wrong_registry_key": mismatched},
        [],
    )

    assert store.get_model_artifact("run-1", "random_forest") is not None
    assert store.get_model_artifact("run-1", "wrong_registry_key") is None
    failure = store.get_store_failures("run-1")[0]
    assert failure.model_id == "wrong_registry_key"


def test_internal_service_returns_unavailable_as_none_and_summary_is_lightweight() -> None:
    store = InMemoryEvaluationArtifactStore()
    artifact = _classification_artifact("logistic_regression", "full")
    store.save_run_artifacts("run-1", {"logistic_regression": artifact}, [])

    assert get_model_artifact("missing", "logistic_regression", store) is None
    assert list_model_artifacts("missing", store) == {}
    summary = to_evaluation_summary(get_model_artifact("run-1", "logistic_regression", store))
    payload = summary.model_dump(mode="json")
    assert summary.available is True
    assert summary.full_details_available is True
    assert summary.confusion_matrix
    assert "roc_curve" not in payload
    assert "precision_recall_curve" not in payload
    assert "points" not in payload


def test_store_preserves_regression_light_and_full_payloads_without_recalculation() -> None:
    store = InMemoryEvaluationArtifactStore()
    light = build_evaluation_artifact(
        "ridge", 1, "regression", "k_fold", "rmse", regression_oof(), detail_level="light"
    )
    full = build_evaluation_artifact(
        "random_forest_regressor", 1, "regression", "k_fold", "rmse", regression_oof(), detail_level="full"
    )
    store.save_run_artifacts("run-1", {"ridge": light, "random_forest_regressor": full}, [])

    assert store.get_model_artifact("run-1", "ridge") == light
    assert store.get_model_artifact("run-1", "random_forest_regressor") == full

