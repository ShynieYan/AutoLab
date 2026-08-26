from app.evaluation.service import build_evaluation_artifact
from app.evaluation.schemas import ModelComparisonRow, ModelComparisonSummary
from app.evaluation.store import PersistentEvaluationArtifactStore
from tests.evaluation.factories import binary_oof


def test_artifact_survives_store_recreation(tmp_path) -> None:
    root = tmp_path / "experiments"
    artifact = build_evaluation_artifact(
        "logistic_regression", 1, "binary_classification", "stratified_k_fold",
        "f1", binary_oof(), "predict_proba", detail_level="full",
    )
    PersistentEvaluationArtifactStore(root).save_run_artifacts(
        "run-history", {artifact.model_id: artifact}, []
    )

    loaded = PersistentEvaluationArtifactStore(root).get_model_artifact(
        "run-history", "logistic_regression"
    )

    assert loaded == artifact
    assert loaded.classification.roc_curve is not None
    assert loaded.classification.precision_recall_curve is not None
    payload = (root / "run-history" / "evaluation_artifacts.json").read_text("utf-8")
    assert "patient_id" not in payload
    assert "subject_id" not in payload


def test_model_comparison_survives_store_recreation(tmp_path) -> None:
    root = tmp_path / "experiments"
    comparison = ModelComparisonSummary(
        run_id="run-comparison",
        task_type="classification",
        primary_metric="macro_f1",
        metric_direction="maximize",
        best_model_id="logistic_regression",
        rows=[ModelComparisonRow(
            rank=1,
            model_id="logistic_regression",
            display_name="逻辑回归",
            model_type="linear",
            primary_metric="macro_f1",
            primary_score=0.91,
            status="completed",
            is_best=True,
        )],
    )
    PersistentEvaluationArtifactStore(root).save_run_artifacts(
        "run-comparison", {}, [], comparison
    )

    loaded = PersistentEvaluationArtifactStore(root).get_comparison_summary("run-comparison")

    assert loaded == comparison
    assert loaded.rows[0].primary_score == 0.91


def test_historical_v1_artifact_remains_readable(tmp_path) -> None:
    root = tmp_path / "experiments"
    artifact = build_evaluation_artifact(
        "logistic_regression", 1, "binary_classification", "stratified_k_fold",
        "f1", binary_oof(), "predict_proba", detail_level="full",
    )
    payload = artifact.model_dump(mode="json")
    payload["schema_version"] = "1.0"
    for key in ("fold_stability", "resources", "best_params", "learning_curve", "permutation_importance", "residual_summary"):
        payload.pop(key, None)
    target = root / "run-old" / "evaluation_artifacts.json"
    target.parent.mkdir(parents=True)
    target.write_text(__import__("json").dumps({"schema_version": "1.0", "artifacts": {"logistic_regression": payload}}), "utf-8")

    loaded = PersistentEvaluationArtifactStore(root).get_model_artifact("run-old", "logistic_regression")
    assert loaded is not None and loaded.schema_version == "1.0"
    assert loaded.learning_curve is None and loaded.permutation_importance is None
