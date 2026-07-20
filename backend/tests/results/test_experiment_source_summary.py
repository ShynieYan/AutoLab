from app.results.aggregation import build_experiment_summary
from app.results.context_store import ResultsContext
from app.run.schemas import RunRecord, RunStatus
from app.setup.confirmation import ConfirmedPlanStore
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.plan_store import PersistentConfirmedPlanStore
from app.setup.schemas import PlanConfirmRequest
from tests.analyst.factories import make_result
from tests.setup.factories import make_classification_summary, make_request, user_decision


def test_results_source_uses_confirmed_plan_and_original_decision_reasons(tmp_path) -> None:
    summary = make_classification_summary()
    request = make_request("hybrid", {
        "metric": user_decision("macro_f1", "类别不均衡，因此用户确认使用 Macro F1。"),
        "validation": user_decision("stratified_k_fold", "保持每折类别比例稳定。"),
        "models": user_decision(["random_forest", "logistic_regression"], "对比树模型与线性基线。"),
    })
    store = ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans"))
    preview = store.register_preview(
        build_plan_preview_v2(summary, request), request, resolve_preview_constraints(summary, request)
    )
    confirmed = store.confirm(preview.plan_id, PlanConfirmRequest(revision=1))
    record = RunRecord(
        run_id="run-source", experiment_id="experiment", status=RunStatus.COMPLETED,
        result=make_result(), confirmed_plan_snapshot=confirmed,
    )

    response = build_experiment_summary(record, ResultsContext(plan=confirmed.experiment_plan, dataset_summary=summary))

    source = response.experiment_source
    assert source.plan_id == confirmed.plan_id
    assert source.revision == 1
    assert source.control_mode == "hybrid"
    reasons = {item.field: item.reason for item in source.decisions}
    assert reasons["metric"] == "类别不均衡，因此用户确认使用 Macro F1。"
    assert reasons["validation"] == "保持每折类别比例稳定。"
    assert response.analysis.best_model == "random_forest"
    assert response.run.presentation.source == "confirmed_plan"
    assert response.run.presentation.metric == "macro_f1"
    assert response.run.presentation.target == confirmed.experiment_plan.target_column


def test_historical_run_without_confirmed_plan_has_no_source_card() -> None:
    from tests.analyst.factories import make_plan
    record = RunRecord(run_id="old", experiment_id="old", status=RunStatus.COMPLETED, result=make_result())
    response = build_experiment_summary(record, ResultsContext(plan=make_plan()))
    assert response.experiment_source is None
    assert response.run.presentation.source == "experiment_plan"
    assert response.run.presentation.plan_available is True
