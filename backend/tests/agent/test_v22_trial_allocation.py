from pathlib import Path
from types import SimpleNamespace

from app.agent.schemas import PermissionEnvelope
from app.agent.service import AgentService
from app.automl.config_schema import ModelRankingItem
from app.planner.plan_compiler import compile_plan
from app.planner.plan_validator import validate_plan
from tests.agent.test_real_engine_e2e import _service_for_dataset, _write_classification


def _candidate_by_round(detail):
    return {item.round_id: item for item in detail.candidate_plans}


def test_trial_allocation_delta_candidate_compiler_and_real_engine(tmp_path: Path) -> None:
    csv_path = tmp_path / "allocation.csv"
    _write_classification(csv_path)
    service, runs, _artifacts, confirmed, request = _service_for_dataset(
        tmp_path, csv_path, "macro_f1", "standard",
        ["logistic_regression", "random_forest", "gradient_boosting"],
    )
    request.permission_envelope = PermissionEnvelope(allowed_actions=["establish_baseline", "allocate_model_trials"])
    detail = service.run_multi_round(service.create_session(request).session_id)

    second = detail.rounds[1]
    candidate = _candidate_by_round(detail)[second.round_id]
    deltas = [item for item in candidate.plan_deltas if item.operation_type == "allocate_model_trials"]
    assert len(deltas) == len(candidate.plan.models.included)
    assert sum(item.after_trials for item in deltas) <= 100
    best = min(deltas, key=lambda item: item.previous_rank or 999)
    trailing = max(deltas, key=lambda item: item.previous_rank or -1)
    assert best.after_trials > trailing.after_trials
    assert all(item.compiler_result == "passed" for item in deltas)
    assert all(item.reason and item.evidence_refs for item in deltas)

    quotas = {item.id: item.trial_quota for item in candidate.plan.models.included}
    assert quotas == {item.target_model_id: item.after_trials for item in deltas}
    compiled = compile_plan(candidate.plan, validate_plan(candidate.plan))
    assert {item.id: item.trial_quota for item in compiled.config.models} == quotas

    result = runs.get_run(second.run_id).result
    for model_id, quota in quotas.items():
        details = result.metrics[model_id]
        assert details["allocated_trials"] == quota
        assert details["actual_trials"] == min(quota, details["available_parameter_combinations"])
        assert len(details["trials"]) == details["actual_trials"]
    assert candidate.plan.target_column == confirmed.experiment_plan.target_column
    assert candidate.plan.group_column == confirmed.experiment_plan.group_column
    assert candidate.plan.metric == confirmed.experiment_plan.metric
    assert candidate.plan.validation == confirmed.experiment_plan.validation


def test_top_models_close_are_balanced_and_adjusted_space_gets_bonus() -> None:
    service = AgentService()
    plan = SimpleNamespace(models=SimpleNamespace(included=[
        SimpleNamespace(id="random_forest", trial_quota=None, parameter_search_space={"max_depth": [3, 5, 8, 12]}),
        SimpleNamespace(id="gradient_boosting", trial_quota=None, parameter_search_space=None),
        SimpleNamespace(id="logistic_regression", trial_quota=None, parameter_search_space=None),
    ]))
    ranking = [
        ModelRankingItem(rank=1, model_id="random_forest", score=0.900, metric="macro_f1", fit_time_sec=1),
        ModelRankingItem(rank=2, model_id="gradient_boosting", score=0.895, metric="macro_f1", fit_time_sec=1),
        ModelRankingItem(rank=3, model_id="logistic_regression", score=0.893, metric="macro_f1", fit_time_sec=1),
    ]
    metrics = {item.model_id: {"trials": [{}], "best_fold_scores": [0.89, 0.90, 0.91]} for item in ranking}
    record = SimpleNamespace(result=SimpleNamespace(ranking=ranking, metrics=metrics))
    allocations = service._allocate_model_trials(plan, record, 20)
    quotas = {item["model_id"]: item["after_trials"] for item in allocations}
    assert max(quotas.values()) - min(quotas.values()) <= 5
    assert quotas["random_forest"] > quotas["logistic_regression"]
    assert sum(quotas.values()) == 20


def test_flash_risk_caps_top_model_and_failed_model_gets_zero() -> None:
    service = AgentService()
    plan = SimpleNamespace(models=SimpleNamespace(included=[
        SimpleNamespace(id="random_forest", trial_quota=None, parameter_search_space=None),
        SimpleNamespace(id="ridge", trial_quota=None, parameter_search_space=None),
        SimpleNamespace(id="svm", trial_quota=None, parameter_search_space=None),
    ]))
    ranking = [
        ModelRankingItem(rank=1, model_id="random_forest", score=0.9, metric="macro_f1", fit_time_sec=1),
        ModelRankingItem(rank=2, model_id="ridge", score=0.89, metric="macro_f1", fit_time_sec=1),
    ]
    metrics = {item.model_id: {"trials": [{}], "best_fold_scores": [0.89, 0.9, 0.91]} for item in ranking}
    record = SimpleNamespace(result=SimpleNamespace(ranking=ranking, metrics=metrics))
    allocations = service._allocate_model_trials(plan, record, 12, resource_risk=True)
    quotas = {item["model_id"]: item["after_trials"] for item in allocations}
    assert quotas["random_forest"] < quotas["ridge"]
    assert quotas["svm"] == 0
    assert sum(quotas.values()) <= 12
