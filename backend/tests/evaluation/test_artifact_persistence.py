from app.evaluation.service import build_evaluation_artifact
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

