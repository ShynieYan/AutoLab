from pathlib import Path

from app.automl.config_schema import ExperimentRunResult, ModelRankingItem
from app.delivery.report_service import AlgorithmReportService
from app.evaluation.schemas import (
    ClassificationEvaluation,
    ConfusionMatrixArtifact,
    EvaluationArtifact,
    EvaluationWarning,
    PlotSampleMetadata,
    PredictionCoverage,
    RegressionEvaluation,
)
from app.run.store import PersistentRunStore


class EmptyExports:
    def list_for_run(self, _run_id):
        return []


class ArtifactStore:
    def __init__(self, artifact=None):
        self.artifact = artifact

    def get_model_artifact(self, _run_id, _model_id):
        return self.artifact


def coverage():
    return PredictionCoverage(original_count=40, predicted_count=40, missing_count=0, duplicate_count=0, complete_oof=True)


def completed_result(metric="macro_f1"):
    return ExperimentRunResult(
        status="completed",
        experiment_id="report-experiment",
        best_model="random_forest",
        ranking=[
            ModelRankingItem(rank=1, model_id="random_forest", score=0.81, metric=metric, best_params={}, fit_time_sec=1.25),
            ModelRankingItem(rank=2, model_id="logistic_regression", score=0.77, metric=metric, best_params={}, fit_time_sec=0.2),
        ],
        failed_models=[],
    )


def service_for(tmp_path, artifact=None, experiment_id="report-experiment"):
    store = PersistentRunStore(tmp_path / "runs")
    run = store.create_run(experiment_id)
    store.set_result(run.run_id, completed_result())
    return run, AlgorithmReportService(store, tmp_path / "reports", EmptyExports(), ArtifactStore(artifact))


def test_html_report_is_structured_and_uses_recorded_ranking(tmp_path):
    artifact = EvaluationArtifact(
        model_id="random_forest", task_type="binary_classification", validation_strategy="stratified_k_fold", primary_metric="macro_f1",
        prediction_coverage=coverage(), scalar_metrics={"macro_f1": 0.81},
        classification=ClassificationEvaluation(
            labels=["否", "是"], positive_label="是", positive_label_source="user",
            confusion_matrix=ConfusionMatrixArtifact(labels=["否", "是"], matrix=[[18, 2], [3, 17]]),
            class_metrics=[], accuracy=0.875, macro_f1=0.874,
        ),
        warnings=[EvaluationWarning(code="RECALL_RISK", message="少数类召回率需要复核。")],
    )
    run, service = service_for(tmp_path, artifact, "<script>alert(1)</script>")
    report = service.create(run.run_id, "html")
    content = Path(report.file_path).read_text("utf-8")
    assert all(title in content for title in ("实验摘要", "模型性能与训练耗时", "最佳模型评估", "风险与失败模型", "证据完整度", "限制说明"))
    assert "随机森林分类器" in content and "1.2500 s" in content and "少数类召回率需要复核" in content
    assert "<script>alert(1)</script>" not in content and "&lt;script&gt;alert(1)&lt;/script&gt;" in content
    assert report.content_sections["leaderboard"]["rows"][0]["fit_time_sec"] == 1.25


def test_regression_report_uses_saved_metrics_without_points(tmp_path):
    artifact = EvaluationArtifact(
        model_id="random_forest", task_type="regression", validation_strategy="k_fold", primary_metric="rmse",
        prediction_coverage=coverage(), scalar_metrics={"rmse": 0.3},
        regression=RegressionEvaluation(mae=0.2, mse=0.09, rmse=0.3, r2=0.7, points=[], sample_metadata=PlotSampleMetadata(sampled=False, original_count=40, display_count=40)),
    )
    run, service = service_for(tmp_path, artifact)
    report = service.create(run.run_id, "html")
    evaluation = report.content_sections["best_model_evaluation"]
    assert evaluation["regression"]["metrics"] == {"mae": 0.2, "mse": 0.09, "rmse": 0.3, "r2": 0.7}
    assert "points" not in evaluation["regression"]


def test_missing_artifact_and_sensitive_values_degrade_safely(tmp_path):
    run, service = service_for(tmp_path)
    report = service.create(run.run_id, "html")
    assert report.content_sections["best_model_evaluation"]["status"] == "evidence_insufficient"
    assert "记录不可用" in Path(report.file_path).read_text("utf-8")
    assert service._sanitize({"patient_id": "secret", "source_path": "C:/Users/name/raw.csv", "metric": 0.8}) == {"metric": 0.8}
