from app.api import routes_history
from app.evaluation.store import PersistentEvaluationArtifactStore
from app.run.store import PersistentRunStore
from tests.history.test_history_service import _confirmed, _run


def test_history_list_detail_and_compare_routes_use_persisted_assets(tmp_path, monkeypatch) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    confirmed = _confirmed(tmp_path)
    first, second = _run(runs, confirmed), _run(runs, confirmed, 0.01)
    monkeypatch.setattr(routes_history, "default_run_store", runs)
    monkeypatch.setattr(routes_history, "default_evaluation_artifact_store", artifacts)

    history = routes_history.list_experiments()
    detail = routes_history.get_experiment_detail(first.run_id)
    comparison = routes_history.compare_experiments(first.run_id, second.run_id)

    assert history.total == 2
    assert detail.experiment.run_id == first.run_id
    assert comparison.result_comparison.directly_comparable is False
    assert comparison.comparability.status == "evidence_insufficient"
