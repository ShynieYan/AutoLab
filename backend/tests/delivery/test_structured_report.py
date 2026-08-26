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
    LearningCurveArtifact,
    LearningCurvePoint,
    ModelComparisonRow,
    ModelComparisonSummary,
    PermutationImportanceArtifact,
    PermutationImportanceItem,
)
from app.run.store import PersistentRunStore


class EmptyExports:
    def list_for_run(self, _run_id):
        return []


class ArtifactStore:
    def __init__(self, artifact=None, comparison=None):
        self.artifact = artifact
        self.comparison = comparison

    def get_model_artifact(self, _run_id, _model_id):
        return self.artifact

    def get_comparison_summary(self, _run_id):
        return self.comparison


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


def service_for(tmp_path, artifact=None, experiment_id="report-experiment", comparison=None):
    store = PersistentRunStore(tmp_path / "runs")
    run = store.create_run(experiment_id)
    store.set_result(run.run_id, completed_result())
    return run, AlgorithmReportService(store, tmp_path / "reports", EmptyExports(), ArtifactStore(artifact, comparison))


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
    assert all(title in content for title in ("实验摘要", "模型性能与资源", "最佳模型评估", "风险与失败模型", "证据完整度", "限制说明"))
    assert "随机森林分类器" in content and "1.2500 s" in content and "少数类召回率需要复核" in content
    assert "<script>alert(1)</script>" not in content and "&lt;script&gt;alert(1)&lt;/script&gt;" in content
    assert report.content_sections["leaderboard"]["rows"][0]["fit_time_sec"] == 1.25


def test_regression_report_uses_saved_metrics_and_plot_points(tmp_path):
    artifact = EvaluationArtifact(
        model_id="random_forest", task_type="regression", validation_strategy="k_fold", primary_metric="rmse",
        prediction_coverage=coverage(), scalar_metrics={"rmse": 0.3},
        regression=RegressionEvaluation(
            mae=0.2, mse=0.09, rmse=0.3, r2=0.7,
            points=[{"sample_position": 0, "true_value": 1.0, "predicted_value": 0.8, "residual": 0.2}],
            sample_metadata=PlotSampleMetadata(sampled=False, original_count=1, display_count=1),
        ),
    )
    run, service = service_for(tmp_path, artifact)
    report = service.create(run.run_id, "html")
    evaluation = report.content_sections["best_model_evaluation"]
    assert evaluation["regression"]["metrics"] == {"mae": 0.2, "mse": 0.09, "rmse": 0.3, "r2": 0.7}
    assert len(evaluation["regression"]["points"]) == 1
    content = Path(report.file_path).read_text("utf-8")
    assert "预测与残差" in content
    assert "Prediction vs Truth" in content
    assert "Residual Plot" in content


def test_missing_artifact_and_sensitive_values_degrade_safely(tmp_path):
    run, service = service_for(tmp_path)
    report = service.create(run.run_id, "html")
    assert report.content_sections["best_model_evaluation"]["status"] == "evidence_insufficient"
    assert "记录不可用" in Path(report.file_path).read_text("utf-8")
    assert service._sanitize({"patient_id": "secret", "source_path": "C:/Users/name/raw.csv", "metric": 0.8}) == {"metric": 0.8}


def test_html_report_reuses_comparison_and_best_model_diagnostics(tmp_path):
    artifact = EvaluationArtifact(
        model_id="random_forest", task_type="binary_classification", validation_strategy="stratified_k_fold", primary_metric="macro_f1",
        prediction_coverage=coverage(), scalar_metrics={"macro_f1": 0.81},
        classification=ClassificationEvaluation(
            labels=["0", "1"], positive_label="1", positive_label_source="user",
            confusion_matrix=ConfusionMatrixArtifact(labels=["0", "1"], matrix=[[18, 2], [3, 17]]), class_metrics=[],
        ),
        learning_curve=LearningCurveArtifact(
            status="available", metric="macro_f1", metric_direction="maximize", validation_strategy="stratified_k_fold", random_seed=42,
            points=[
                LearningCurvePoint(train_fraction=.2, train_size=20, train_score=.8, validation_score=.7, train_score_std=.01, validation_score_std=.02, successful_folds=3),
                LearningCurvePoint(train_fraction=1, train_size=100, train_score=.9, validation_score=.81, train_score_std=.01, validation_score_std=.02, successful_folds=3),
            ],
        ),
        permutation_importance=PermutationImportanceArtifact(
            status="available", metric="macro_f1", metric_direction="maximize", random_seed=42,
            items=[PermutationImportanceItem(rank=1, feature_name="patient_id", importance_mean=.2, importance_std=.01)],
        ),
    )
    comparison = ModelComparisonSummary(
        task_type="classification", primary_metric="macro_f1", metric_direction="maximize", best_model_id="random_forest",
        rows=[ModelComparisonRow(rank=1, model_id="random_forest", display_name="随机森林分类器", model_type="ensemble", primary_metric="macro_f1", primary_score=.81, fit_time_sec=1.25, status="completed", is_best=True, detail_level="full")],
    )
    run, service = service_for(tmp_path, artifact, comparison=comparison)
    report = service.create(run.run_id, "html")
    content = Path(report.file_path).read_text("utf-8")
    for title in ("模型性能对比", "性能—训练耗时", "Fold 稳定性", "验证表现", "分类报告", "学习曲线", "排列特征重要性"):
        assert title in content
    assert "纵向柱形图" in content and "Mean ± Std" in content
    assert "模型颜色图例" in content and "chart-legend-item" in content
    assert "指标：宏平均 F1" in content and "诊断耗时：0.00 秒" in content
    assert "grid-line" in content and "训练数据比例" in content
    assert "patient_id" not in content and "[sensitive-field-redacted]" in content
    assert report.content_sections["model_comparison"]["best_model_id"] == "random_forest"
