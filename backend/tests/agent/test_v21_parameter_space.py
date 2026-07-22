from pathlib import Path

from app.agent.schemas import BudgetGrant
from app.automl.parameter_space import (
    PROTOCOLS, default_parameter_space, get_parameter_protocol,
    validate_parameter_space,
)
from app.optimization.schemas import OptimizationInsight
from tests.agent.test_real_engine_e2e import (
    _service_for_dataset, _write_classification, _write_regression,
)


def _action_by_round(detail):
    return {item.round_id: item for item in detail.actions}


def _candidate_by_round(detail):
    return {item.round_id: item for item in detail.candidate_plans}


def test_random_forest_boundary_expansion_is_applied_by_real_engine(tmp_path: Path, monkeypatch) -> None:
    csv_path = tmp_path / "rf_parameter_delta.csv"
    _write_classification(csv_path)
    service, runs, _artifacts, confirmed, request = _service_for_dataset(
        tmp_path, csv_path, "macro_f1", "quick", ["random_forest"],
    )
    monkeypatch.setattr("app.agent.service.OptimizationAdvisorService.get_insights", lambda _self, _run_id: [])
    detail = service.run_multi_round(service.create_session(request).session_id)

    second = detail.rounds[1]
    action = _action_by_round(detail)[second.round_id]
    candidate = _candidate_by_round(detail)[second.round_id]
    delta = candidate.plan_deltas[0]
    assert action.action_type == "expand_model_search_space"
    assert delta.target_model_id == "random_forest"
    assert delta.target_parameter in {"n_estimators", "max_depth"}
    assert delta.before_values != delta.after_values
    assert delta.authorization_result == "allowed"
    assert delta.validator_result == "passed"
    assert delta.compiler_result == "passed"
    model = next(item for item in candidate.plan.models.included if item.id == "random_forest")
    assert model.parameter_search_space[delta.target_parameter] == delta.after_values
    trials = runs.get_run(second.run_id).result.metrics["random_forest"]["trials"]
    assert {item["params"][delta.target_parameter] for item in trials} == set(delta.after_values)
    assert candidate.plan.target_column == confirmed.experiment_plan.target_column
    assert candidate.plan.group_column == confirmed.experiment_plan.group_column
    assert candidate.plan.metric == confirmed.experiment_plan.metric
    assert candidate.plan.validation == confirmed.experiment_plan.validation


def test_ridge_boundary_expansion_is_applied_by_real_engine(tmp_path: Path) -> None:
    csv_path = tmp_path / "ridge_parameter_delta.csv"
    _write_regression(csv_path)
    service, runs, _artifacts, _confirmed, request = _service_for_dataset(
        tmp_path, csv_path, "rmse", "quick", ["ridge"],
    )
    detail = service.run_multi_round(service.create_session(request).session_id)

    second = detail.rounds[1]
    delta = _candidate_by_round(detail)[second.round_id].plan_deltas[0]
    assert delta.target_model_id == "ridge"
    assert delta.target_parameter == "alpha"
    trials = runs.get_run(second.run_id).result.metrics["ridge"]["trials"]
    assert {item["params"]["alpha"] for item in trials} == set(delta.after_values)


def test_stability_and_flash_insights_reduce_complexity(tmp_path: Path, monkeypatch) -> None:
    csv_path = tmp_path / "risk_complexity.csv"
    _write_classification(csv_path)
    for folder, insight_id, insight_type in [
        ("stability", "stability_cv_std_high", "stability_issue"),
        ("flash", "deployment_flash_limit_filtered", "resource_issue"),
    ]:
        service, _runs, _artifacts, _confirmed, request = _service_for_dataset(
            tmp_path / folder, csv_path, "macro_f1", "quick", ["random_forest"],
        )
        insight = OptimizationInsight(
            id=insight_id, type=insight_type, severity="important", title="验收风险",
            description="真实结果触发复杂度调整。", recommendation="降低复杂度。", source="Evaluation Rule",
        )
        monkeypatch.setattr(
            "app.agent.service.OptimizationAdvisorService.get_insights",
            lambda _self, _run_id, value=insight: [value],
        )
        detail = service.run_multi_round(service.create_session(request).session_id)
        second = detail.rounds[1]
        assert _action_by_round(detail)[second.round_id].action_type == "reduce_model_complexity"
        delta = _candidate_by_round(detail)[second.round_id].plan_deltas[0]
        assert delta.operation_type == "reduce_model_complexity"
        assert insight_id in delta.evidence_sources


def test_parameter_delta_budget_gate_prevents_next_run(tmp_path: Path) -> None:
    csv_path = tmp_path / "parameter_budget_gate.csv"
    _write_classification(csv_path)
    service, runs, _artifacts, _confirmed, request = _service_for_dataset(
        tmp_path, csv_path, "macro_f1", "quick", ["random_forest"],
    )
    request.budget = BudgetGrant(max_rounds=3, max_total_trials=2, max_runtime_minutes=10)
    detail = service.run_multi_round(service.create_session(request).session_id)

    assert len([item for item in detail.rounds if item.run_id]) == 1
    assert len(runs.list_runs()) == 1
    assert detail.rounds[-1].status == "cancelled"
    assert detail.rounds[-1].end_reason == "budget_exhausted_before_run"
    assert detail.session.stop_resolution.primary_reason == "budget_exhausted"
    assert detail.session.budget_consumption.trials_used <= 2


def test_parameter_protocol_rejects_unknown_or_unsafe_values_and_marks_unsupported() -> None:
    assert not get_parameter_protocol("linear_regression").supported
    try:
        validate_parameter_space("linear_regression", {"fake": [1]})
        raise AssertionError("unsupported model must be rejected")
    except ValueError as exc:
        assert str(exc) == "当前版本暂不支持该模型的参数空间自动调整。"

    try:
        validate_parameter_space("ridge", {"alpha": [999999]})
        raise AssertionError("unsafe value must be rejected")
    except ValueError as exc:
        assert "超出安全边界" in str(exc)

    for model_id, protocol in PROTOCOLS.items():
        if not protocol.supported:
            continue
        task = "regression" if model_id in {"ridge", "svr", "knn_regressor", "decision_tree_regressor", "random_forest_regressor", "gradient_boosting_regressor", "xgboost_regressor"} else "classification"
        space = default_parameter_space(model_id, task, "standard")
        validate_parameter_space(model_id, space)
