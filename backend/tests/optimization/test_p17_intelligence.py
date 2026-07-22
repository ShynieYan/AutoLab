from pathlib import Path

from app.delivery.lineage import LineageService, LineageStore
from app.evaluation.store import PersistentEvaluationArtifactStore
from app.intelligence.service import ExperimentIntelligenceService
from app.run.schemas import ExperimentMetadata, RunReproducibilityEvidence
from app.run.store import PersistentRunStore
from tests.analyst.factories import make_result
from tests.history.test_history_service import _confirmed


def _run(runs, confirmed, digest):
    value = runs.create_run(
        confirmed.experiment_plan.experiment_name,
        plan_id=confirmed.plan_id, plan_revision=confirmed.revision,
        confirmed_plan_snapshot=confirmed, experiment_plan_snapshot=confirmed.experiment_plan,
        experiment_metadata=ExperimentMetadata(
            dataset_id=confirmed.dataset_id, task_type="classification", target="target",
            metric="macro_f1", validation="stratified_k_fold", models=["random_forest"], search_budget="standard",
        ),
    )
    runs.set_result(value.run_id, make_result())
    runs.set_reproducibility(value.run_id, RunReproducibilityEvidence(evidence_status="complete", dataset_sha256=digest, split_fingerprint="d" * 64))
    return value


def test_intelligence_is_deterministic_evidence_backed_and_has_no_actions(tmp_path: Path):
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    confirmed = _confirmed(tmp_path)
    baseline = _run(runs, confirmed, "a" * 64)
    candidate = _run(runs, confirmed, "a" * 64)
    lineage = LineageService(runs, LineageStore(tmp_path / "lineage"))
    service = ExperimentIntelligenceService(runs, artifacts, lineage)
    first = service.generate(candidate.run_id, baseline.run_id)
    second = service.generate(candidate.run_id, baseline.run_id)
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert all(item.evidence for item in first.statements)
    assert all(item.auto_execute is False for item in first.statements)
    assert {item.kind for item in first.statements} >= {"observation", "inference", "recommendation"}
    assert any(edge.relation_type == "analyzed_by" for edge in lineage.store.list())


def test_intelligence_never_claims_delta_when_dataset_hash_differs(tmp_path: Path):
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    confirmed = _confirmed(tmp_path)
    baseline = _run(runs, confirmed, "a" * 64)
    candidate = _run(runs, confirmed, "b" * 64)
    report = ExperimentIntelligenceService(runs, artifacts, LineageService(runs, LineageStore(tmp_path / "lineage"))).generate(candidate.run_id, baseline.run_id)
    assert report.comparability.status == "not_comparable"
    assert any(item.code == "NOT_COMPARABLE" for item in report.statements)
    assert not any(item.code == "BASELINE_DELTA" for item in report.statements)
