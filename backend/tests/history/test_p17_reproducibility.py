from pathlib import Path

from app.delivery.lineage import LineageService, LineageStore
from app.delivery.reproducibility import canonical_sha256
from app.history.service import ExperimentHistoryService
from app.run.schemas import ExperimentMetadata, RunReproducibilityEvidence
from app.run.store import PersistentRunStore
from app.evaluation.store import PersistentEvaluationArtifactStore


def test_canonical_hash_is_key_order_independent():
    assert canonical_sha256({"b": 2, "a": 1}) == canonical_sha256({"a": 1, "b": 2})


def test_p16_run_without_evidence_is_explicitly_insufficient(tmp_path: Path):
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    record = runs.create_run("legacy", experiment_metadata=ExperimentMetadata(
        dataset_id="dataset-1", task_type="classification", target="target",
        metric="macro_f1", validation="stratified_k_fold", models=[], search_budget="quick",
    ))
    response = ExperimentHistoryService(runs, artifacts).reproduction_preflight(record.run_id)
    assert response.overall_status == "evidence_insufficient"
    assert response.limitations


def test_lineage_records_reproduction_parent_without_rewriting_run(tmp_path: Path):
    runs = PersistentRunStore(tmp_path / "runs")
    record = runs.create_run("reproduction", plan_id="plan-2", plan_revision=1,
        reproduction_of_run_id="run-source", experiment_metadata=ExperimentMetadata(
            dataset_id="dataset-1", task_type="regression", target="target",
            metric="rmse", validation="k_fold", models=["ridge"], search_budget="quick",
        ))
    runs.set_reproducibility(record.run_id, RunReproducibilityEvidence(
        evidence_status="complete", dataset_sha256="a" * 64,
        confirmed_plan_sha256="b" * 64, compiled_yaml_sha256="c" * 64,
        random_seed=42, split_fingerprint="d" * 64,
    ))
    service = LineageService(runs, LineageStore(tmp_path / "lineage"))
    graph = service.graph(record.run_id)
    assert graph is not None
    assert any(edge.relation_type == "reproduces" and edge.source.entity_id == "run-source" for edge in graph.edges)
    assert runs.get_run(record.run_id).reproduction_of_run_id == "run-source"
