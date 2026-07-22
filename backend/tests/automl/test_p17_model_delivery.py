import json
import pickle
from pathlib import Path

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from app.automl.config_schema import ExperimentRunResult, ModelRankingItem
from app.delivery.export_service import ModelExportService
from app.delivery.lineage import LineageService, LineageStore
from app.run.schemas import ExperimentMetadata, RunReproducibilityEvidence
from app.run.store import PersistentRunStore


def test_model_package_load_validation_benchmark_and_tamper_detection(tmp_path: Path):
    runs = PersistentRunStore(tmp_path / "runs")
    record = runs.create_run("delivery", plan_id="plan-1", plan_revision=1, experiment_metadata=ExperimentMetadata(
        dataset_id="dataset-1", task_type="classification", target="target",
        metric="accuracy", validation="k_fold", models=["logistic_regression"], search_budget="quick",
    ))
    artifact_dir = runs.run_dir(record.run_id) / "model_artifacts" / "logistic_regression"
    artifact_dir.mkdir(parents=True)
    frame = pd.DataFrame({"x": [0.0, 1.0, 2.0, 3.0]})
    pipeline = Pipeline([("model", LogisticRegression(random_state=42))]).fit(frame, [0, 0, 1, 1])
    model_path = artifact_dir / "model_bundle.pkl"
    model_path.write_bytes(pickle.dumps({"pipeline": pipeline, "target_label_encoder": None}))
    schema_path = artifact_dir / "artifact_schema.json"
    schema_path.write_text(json.dumps({
        "schema_version": "1.0", "model_id": "logistic_regression",
        "features": [{"name": "x", "dtype": "float64", "required": True}],
        "target_name": "target", "label_mapping": {}, "best_params": {},
        "sample_input": [{"x": 1.0}], "sample_prediction": [0],
    }), "utf-8")
    result = ExperimentRunResult(
        status="completed", experiment_id="delivery", best_model="logistic_regression",
        ranking=[ModelRankingItem(rank=1, model_id="logistic_regression", score=1.0, metric="accuracy", best_params={}, fit_time_sec=.1)],
        metrics={"_final_model_artifact": {"status": "available", "model_id": "logistic_regression", "path": str(model_path), "schema_path": str(schema_path), "flash_kb": 1}},
    )
    runs.set_result(record.run_id, result)
    runs.set_reproducibility(record.run_id, RunReproducibilityEvidence(evidence_status="complete", dataset_sha256="a" * 64))
    lineage = LineageService(runs, LineageStore(tmp_path / "lineage"))
    service = ModelExportService(runs, tmp_path / "exports", lineage)
    exported = service.create(record.run_id, "logistic_regression")
    assert service.validate(exported.export_id) is True
    deployment = service.deployment_validation(exported.export_id, repetitions=5)
    assert deployment.flash.status == "measured"
    assert deployment.host_inference.status == "measured"
    assert deployment.ram.status == "unsupported"
    assert deployment.target_device.status == "target_device_validation_required"
    assert any(edge.relation_type == "exported_as" for edge in lineage.store.list())
    graph = lineage.graph(record.run_id)
    assert any(edge.relation_type == "validated_by" for edge in graph.edges)
    (Path(exported.package_path) / "model_bundle.pkl").write_bytes(b"tampered")
    assert service.validate(exported.export_id) is False


def test_final_delivery_failure_does_not_change_completed_run_ranking(tmp_path: Path):
    runs = PersistentRunStore(tmp_path / "runs")
    record = runs.create_run("delivery")
    result = ExperimentRunResult(
        status="completed", experiment_id="delivery", best_model="random_forest",
        ranking=[ModelRankingItem(rank=1, model_id="random_forest", score=.8, metric="accuracy", best_params={}, fit_time_sec=.1)],
        metrics={"_final_model_artifact": {"status": "failed", "model_id": "random_forest", "error": "serialization failed"}},
    )
    runs.set_result(record.run_id, result)
    saved = runs.get_run(record.run_id)
    assert saved.status.value == "COMPLETED"
    assert saved.result.ranking[0].score == .8
