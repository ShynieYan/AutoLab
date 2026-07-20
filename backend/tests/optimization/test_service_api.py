import pytest
from fastapi import HTTPException

from app.api import routes_history
from app.evaluation.store import PersistentEvaluationArtifactStore
from app.optimization.service import OptimizationAdvisorService
from app.run.store import PersistentRunStore
from tests.optimization.test_rules import _artifact, _record


def test_service_and_api_return_structured_insights(tmp_path, monkeypatch) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    record = _record(runs)
    artifact = _artifact(accuracy=0.93, macro_f1=0.70)
    artifacts.save_run_artifacts(record.run_id, {"random_forest": artifact}, [])
    monkeypatch.setattr(routes_history, "default_run_store", runs)
    monkeypatch.setattr(routes_history, "default_evaluation_artifact_store", artifacts)

    insights = routes_history.get_optimization_insights(record.run_id)
    history = routes_history.list_experiments()

    assert insights[0].source in {"Evaluation Rule", "Experiment History Rule"}
    assert history.items[0].optimization_insight_count == len(insights)


def test_no_evidence_returns_empty_and_missing_run_is_404(tmp_path, monkeypatch) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    record = runs.create_run(experiment_id="legacy-empty")
    service = OptimizationAdvisorService(runs, artifacts)
    assert service.get_insights(record.run_id) == []
    assert service.get_insights("missing") is None
    monkeypatch.setattr(routes_history, "default_run_store", runs)
    monkeypatch.setattr(routes_history, "default_evaluation_artifact_store", artifacts)
    with pytest.raises(HTTPException) as error:
        routes_history.get_optimization_insights("missing")
    assert error.value.status_code == 404
