from app.automl.execution_bundle import ArtifactGenerationFailure
from app.evaluation.schemas import ConfusionMatrixArtifact, EvaluationWarning
from app.evaluation.service import build_evaluation_artifact
from app.evaluation.store import ArtifactStoreFailure, InMemoryEvaluationArtifactStore
from app.results import aggregation
from app.results.context_store import ResultsContext
from app.run.schemas import RunRecord, RunStatus
from tests.analyst.factories import make_plan, make_result
from tests.evaluation.factories import binary_oof, regression_oof


def _record() -> RunRecord:
    return RunRecord(
        run_id="run-summary",
        experiment_id="experiment-1",
        status=RunStatus.COMPLETED,
        result=make_result(),
    )


def _context() -> ResultsContext:
    return ResultsContext(plan=make_plan())


def _classification_artifact(model_id: str, detail_level: str):
    artifact = build_evaluation_artifact(
        model_id, 1, "binary_classification", "stratified_k_fold", "macro_f1",
        binary_oof(), "predict_proba", detail_level=detail_level,
    )
    return artifact.model_copy(update={
        "warnings": [EvaluationWarning(code="TEST_WARNING", message="test")]
    })


def test_summary_uses_ranking_order_and_contains_only_lightweight_evaluation_data() -> None:
    store = InMemoryEvaluationArtifactStore()
    store.save_run_artifacts(
        "run-summary",
        {
            "logistic_regression": _classification_artifact("logistic_regression", "light"),
            "random_forest": _classification_artifact("random_forest", "full"),
        },
        [ArtifactGenerationFailure(model_id="failed", message="generation failed")],
    )
    store.record_store_failure(ArtifactStoreFailure(run_id="run-summary", model_id="failed", message="store failed"))

    response = aggregation.build_experiment_summary(_record(), _context(), store)
    summary = response.evaluation_summary
    assert summary is not None
    assert summary.available is True
    assert summary.best_model_id == "random_forest"
    assert [model.model_id for model in summary.models] == ["random_forest", "logistic_regression"]
    assert [model.detail_level for model in summary.models] == ["full", "light"]
    assert summary.models[0].scalar_metrics["accuracy"] is not None
    assert summary.models[0].prediction_coverage.complete_oof is True
    assert summary.models[0].warning_codes == ["TEST_WARNING"]
    assert summary.generation_failure_count == 1
    assert summary.store_failure_count == 1
    payload = response.model_dump(mode="json")["evaluation_summary"]
    serialized = str(payload)
    assert "roc_curve" not in serialized
    assert "precision_recall_curve" not in serialized
    assert "points" not in serialized
    assert "sample_positions" not in serialized


def test_large_confusion_matrix_is_omitted_but_marked_available_in_detail() -> None:
    store = InMemoryEvaluationArtifactStore()
    artifact = _classification_artifact("random_forest", "full")
    labels = [f"class-{index}" for index in range(21)]
    matrix = [[1 if row == column else 0 for column in range(21)] for row in range(21)]
    large_matrix = ConfusionMatrixArtifact(labels=labels, matrix=matrix)
    classification = artifact.classification.model_copy(
        update={"labels": labels, "confusion_matrix": large_matrix}
    )
    artifact = artifact.model_copy(update={"classification": classification})
    store.save_run_artifacts("run-summary", {"random_forest": artifact}, [])

    summary = aggregation.build_experiment_summary(_record(), _context(), store).evaluation_summary
    model = summary.models[0]
    assert model.available is True
    assert model.confusion_matrix is None
    assert model.confusion_matrix_available_in_detail is True


def test_regression_points_are_never_in_summary() -> None:
    store = InMemoryEvaluationArtifactStore()
    artifact = build_evaluation_artifact(
        "random_forest", 1, "regression", "k_fold", "rmse",
        regression_oof(), detail_level="full",
    )
    assert artifact.regression.points
    store.save_run_artifacts("run-summary", {"random_forest": artifact}, [])

    response = aggregation.build_experiment_summary(_record(), _context(), store)
    payload = response.evaluation_summary.model_dump(mode="json")
    assert "points" not in str(payload)
    assert response.evaluation_summary.models[0].scalar_metrics["rmse"] is not None


def test_historical_run_and_empty_restarted_store_return_structured_unavailable() -> None:
    response = aggregation.build_experiment_summary(
        _record(), _context(), InMemoryEvaluationArtifactStore()
    )

    assert response.run.run_id == "run-summary"
    assert response.result == make_result()
    assert response.analysis.best_model == "random_forest"
    assert response.evaluation_summary.available is False
    assert response.evaluation_summary.unavailable_reason == "evaluation_artifact_not_generated"
    assert [model.detail_level for model in response.evaluation_summary.models] == ["unavailable", "unavailable"]


def test_one_missing_or_unparseable_artifact_does_not_hide_other_models() -> None:
    store = InMemoryEvaluationArtifactStore()
    store.save_run_artifacts(
        "run-summary", {"random_forest": _classification_artifact("random_forest", "full")}, []
    )
    store._artifacts["run-summary"]["logistic_regression"] = {"invalid": "payload"}

    summary = aggregation.build_experiment_summary(_record(), _context(), store).evaluation_summary
    assert summary.available is True
    assert summary.models[0].available is True
    assert summary.models[1].available is False
    assert summary.models[1].warning_codes == ["EVALUATION_ARTIFACT_READ_FAILED"]


def test_artifact_status_or_conversion_exception_does_not_break_analysis(monkeypatch) -> None:
    def fail_status(*args, **kwargs):
        raise RuntimeError("injected status failure")

    monkeypatch.setattr(aggregation, "get_artifact_status", fail_status)
    response = aggregation.build_experiment_summary(
        _record(), _context(), InMemoryEvaluationArtifactStore()
    )
    assert response.analysis.best_model == "random_forest"
    assert response.evaluation_summary.available is False
    assert response.evaluation_summary.unavailable_reason == "evaluation_summary_unavailable"

    monkeypatch.undo()
    store = InMemoryEvaluationArtifactStore()
    store.save_run_artifacts(
        "run-summary", {"random_forest": _classification_artifact("random_forest", "full")}, []
    )

    def fail_conversion(*args, **kwargs):
        raise RuntimeError("injected conversion failure")

    monkeypatch.setattr(aggregation, "_to_evaluation_model_summary", fail_conversion)
    response = aggregation.build_experiment_summary(_record(), _context(), store)
    assert response.result.best_model == "random_forest"
    assert response.analysis.best_model == "random_forest"
    assert response.evaluation_summary.available is False

