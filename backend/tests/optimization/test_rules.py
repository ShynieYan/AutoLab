from app.automl.config_schema import ExperimentRunResult, ModelRankingItem
from app.evaluation.service import build_evaluation_artifact
from app.optimization.rules import (
    evaluation_metric_rules, model_gap_rule, resource_rule,
    stability_rule, validation_history_rule,
)
from app.run.schemas import ExperimentMetadata, RunStatus
from app.run.store import PersistentRunStore
from tests.evaluation.factories import binary_oof


def _artifact(**metrics):
    artifact = build_evaluation_artifact(
        "random_forest", 1, "binary_classification", "stratified_k_fold",
        "macro_f1", binary_oof(), "predict_proba", detail_level="full",
    )
    return artifact.model_copy(update={"scalar_metrics": {**artifact.scalar_metrics, **metrics}})


def _result(scores=(0.80, 0.79, 0.785), folds=(0.80, 0.81, 0.79), resource=None):
    models = ["random_forest", "logistic_regression", "svm"]
    metrics = {"random_forest": {"best_fold_scores": list(folds)}}
    if resource is not None:
        metrics["_deployment_constraints"] = resource
    return ExperimentRunResult(
        status="completed", experiment_id="exp", best_model="random_forest",
        ranking=[ModelRankingItem(rank=i + 1, model_id=model, score=score, metric="macro_f1", best_params={}, fit_time_sec=0.1) for i, (model, score) in enumerate(zip(models, scores))],
        metrics=metrics,
    )


def _record(store, validation="stratified_k_fold", score=0.80, folds=(0.80, 0.81, 0.79)):
    record = store.create_run(
        experiment_id="exp", experiment_metadata=ExperimentMetadata(
            dataset_id="dataset-1", task_type="classification", target="target",
            metric="macro_f1", validation=validation,
            models=["random_forest", "logistic_regression", "svm"], search_budget="standard",
        ),
    )
    result = _result(scores=(score, score - 0.01, score - 0.015), folds=folds)
    store.set_result(record.run_id, result)
    return store.get_run(record.run_id)


def test_metric_gap_rules_use_real_artifact_values() -> None:
    insights = evaluation_metric_rules(_artifact(accuracy=0.92, macro_f1=0.70, roc_auc=0.91, pr_auc=0.62))
    assert {item.id for item in insights} == {"metric_accuracy_macro_f1_gap", "metric_roc_pr_auc_gap"}
    assert all(item.source == "Evaluation Rule" for item in insights)
    assert any("差值=" in evidence for item in insights for evidence in item.evidence)


def test_model_stability_and_resource_rules(tmp_path) -> None:
    store = PersistentRunStore(tmp_path / "runs")
    record = store.create_run(experiment_id="exp")
    store.set_result(record.run_id, _result(
        folds=(0.95, 0.70, 0.90),
        resource={"flash_limit_enabled": True, "flash_limit_kb": 1024, "flash_evaluations": {"rf": {"actual_flash_kb": 2048, "satisfied": False}}},
    ))
    record = store.get_run(record.run_id)
    assert model_gap_rule(record)[0].type == "model_issue"
    assert stability_rule(record)[0].type == "stability_issue"
    assert resource_rule(record)[0].type == "resource_issue"


def test_group_validation_drop_uses_same_dataset_history(tmp_path) -> None:
    store = PersistentRunStore(tmp_path / "runs")
    baseline = _record(store, "stratified_k_fold", 0.88)
    current = _record(store, "group_k_fold", 0.78)
    insights = validation_history_rule(current, store.list_runs())
    assert len(insights) == 1
    assert insights[0].source == "Experiment History Rule"
    assert baseline.run_id in insights[0].evidence[1]


def test_rules_return_empty_when_thresholds_or_data_are_missing(tmp_path) -> None:
    store = PersistentRunStore(tmp_path / "runs")
    record = _record(store, "stratified_k_fold", 0.80, folds=(0.80, 0.81, 0.79))
    assert evaluation_metric_rules(None) == []
    assert stability_rule(record) == []
    assert validation_history_rule(record, [record]) == []
