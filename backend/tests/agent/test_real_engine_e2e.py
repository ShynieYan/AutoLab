from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from app.agent.schemas import (
    AgentSessionCreateRequest,
    BudgetGrant,
    DatasetRef,
    ExperimentGoal,
    GoalObjective,
)
from app.agent.service import AgentService
from app.agent.store import AgentObjectStores, AgentRoundStore, AgentSessionStore, LineageStore
from app.dataset.analyzer import analyze_dataset
from app.evaluation.store import PersistentEvaluationArtifactStore
from app.run.store import PersistentRunStore
from app.schemas.p1 import ExperimentControl
from app.setup.confirmation import ConfirmedPlanStore
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.plan_store import PersistentConfirmedPlanStore
from app.setup.rule_review import build_ai_review
from app.setup.schemas import FieldDecision, PlanConfirmRequest, PlanPreviewV2Request


def _decision(value, reason: str) -> FieldDecision:
    return FieldDecision(value=value, source="user", locked=False, reason=reason)


def _service_for_dataset(tmp_path: Path, csv_path: Path, metric: str, budget: str, model_ids: Optional[list[str]] = None):
    summary = analyze_dataset(csv_path)
    request = PlanPreviewV2Request(
        dataset_id=summary.dataset_id,
        review=build_ai_review(summary),
        control=ExperimentControl(mode="ai_auto"),
        field_decisions={
            "target": _decision("target", "验收数据的目标变量。"),
            "metric": _decision(metric, "真实链路验收固定主指标。"),
            "search_budget": _decision(budget, "真实链路验收搜索预算。"),
            **({"models": _decision(model_ids, "真实链路验收固定初始模型范围。") } if model_ids else {}),
        },
        experiment_name=f"agent-real-{metric}",
    )
    plans = ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans"))
    preview = build_plan_preview_v2(summary, request)
    registered = plans.register_preview(preview, request, resolve_preview_constraints(summary, request))
    confirmed = plans.confirm(registered.plan_id, PlanConfirmRequest(revision=registered.revision))
    root = tmp_path / "agent"
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    service = AgentService(
        AgentSessionStore(root), AgentRoundStore(root), LineageStore(root),
        AgentObjectStores(root), runs, artifacts, plans,
    )
    direction = "minimize" if metric in {"rmse", "mae", "mse"} else "maximize"
    goal = ExperimentGoal(
        dataset_ref=DatasetRef(
            dataset_id=summary.dataset_id,
            dataset_version="test-v1",
            target="target",
        ),
        objectives=[GoalObjective(
            objective_id="primary",
            metric=metric,
            operator=direction,
            priority="primary",
            reason="验证真实Engine上的自主优化闭环。",
        )],
    )
    create = AgentSessionCreateRequest(
        confirmed_plan_id=confirmed.plan_id,
        goal=goal,
        budget=BudgetGrant(max_rounds=2, max_total_trials=100, max_runtime_minutes=10),
    )
    return service, runs, artifacts, confirmed, create


def _write_classification(path: Path) -> None:
    rng = np.random.default_rng(20260719)
    x1 = rng.normal(size=48)
    x2 = rng.normal(size=48)
    target = (x1 + 0.65 * x2 > 0).astype(int)
    pd.DataFrame({"x1": x1, "x2": x2, "target": target}).to_csv(path, index=False)


def _write_regression(path: Path) -> None:
    values = np.linspace(-3, 3, 48)
    pd.DataFrame({
        "x1": values,
        "x2": np.sin(values),
        "target": 2.4 * values - 0.8 * np.sin(values) + 1.2,
    }).to_csv(path, index=False)


def _actual_trial_count(runs, rounds) -> int:
    total = 0
    for round_value in rounds:
        result = runs.get_run(round_value.run_id).result
        total += sum(
            len(details.get("trials", []))
            for model_id, details in result.metrics.items()
            if not model_id.startswith("_") and isinstance(details, dict)
        )
    return total


def test_real_classification_agent_removes_model_and_persists_lineage(tmp_path: Path) -> None:
    csv_path = tmp_path / "a1b2c3d4e5f6_binary.csv"
    _write_classification(csv_path)
    service, runs, artifacts, confirmed, request = _service_for_dataset(
        tmp_path, csv_path, "macro_f1", "standard",
    )
    created = service.create_session(request)
    detail = service.run_multi_round(created.session_id)

    assert detail.session.status == "completed"
    assert len(detail.rounds) == 2
    assert {item.action_type for item in detail.actions} == {
        "establish_baseline", "remove_low_value_model",
    }
    executable = {item.executable_plan_id: item for item in detail.executable_plans}
    first_models = executable[detail.rounds[0].executable_plan_id].plan.models.included
    second_models = executable[detail.rounds[1].executable_plan_id].plan.models.included
    assert len(executable[detail.rounds[0].executable_plan_id].config_preview["models"]) == len(first_models)
    assert len(executable[detail.rounds[1].executable_plan_id].config_preview["models"]) == len(second_models)
    assert len(first_models) > len(second_models)
    assert len(second_models) >= 1
    second_result = runs.get_run(detail.rounds[1].run_id).result
    assert {item.model_id for item in second_result.ranking} == {item.id for item in second_models}
    assert all(runs.get_run(item.run_id).result.status == "completed" for item in detail.rounds)
    assert all(artifacts.get_status(item.run_id).available_models for item in detail.rounds)
    assert detail.session.current_best_ref.metric_direction == "maximize"
    assert detail.session.current_best_ref.artifact_id is not None
    assert detail.session.budget_consumption.trials_used <= request.budget.max_total_trials
    assert detail.session.budget_consumption.trials_used == _actual_trial_count(runs, detail.rounds)
    assert all(item.artifact_ids for item in detail.rounds)
    assert {event.reason_code for event in detail.lineage} >= {
        "SESSION_CREATED", "PLAN_COMPILED", "RUN_EXECUTED", "CANDIDATE_EVALUATED",
    }
    assert confirmed.experiment_plan.metric.primary == "macro_f1"


def test_real_regression_agent_expands_budget_and_recovers_after_restart(tmp_path: Path) -> None:
    csv_path = tmp_path / "0f1e2d3c4b5a_regression.csv"
    _write_regression(csv_path)
    service, runs, artifacts, _confirmed, request = _service_for_dataset(
        tmp_path, csv_path, "rmse", "quick",
    )
    created = service.create_session(request)
    detail = service.run_multi_round(created.session_id)

    assert detail.session.status == "completed"
    assert len(detail.rounds) == 2
    assert {item.action_type for item in detail.actions} == {
        "establish_baseline", "expand_search_space",
    }
    executable = {item.executable_plan_id: item for item in detail.executable_plans}
    assert executable[detail.rounds[0].executable_plan_id].plan.trial_budget == "quick"
    assert executable[detail.rounds[1].executable_plan_id].plan.trial_budget == "standard"
    assert detail.session.current_best_ref.metric_direction == "minimize"
    first_score = detail.rounds[0].candidate_ref.primary_score
    second_score = detail.rounds[1].candidate_ref.primary_score
    assert detail.rounds[1].comparison_result.primary_delta == first_score - second_score
    assert detail.session.budget_consumption.rounds_used == 2
    assert detail.session.budget_consumption.trials_used > 0
    assert detail.session.budget_consumption.trials_used <= request.budget.max_total_trials
    assert detail.session.budget_consumption.trials_used == _actual_trial_count(runs, detail.rounds)
    assert all(artifacts.get_status(item.run_id).available_models for item in detail.rounds)

    root = service.sessions.root.parent
    restarted = AgentService(
        AgentSessionStore(root), AgentRoundStore(root), LineageStore(root),
        AgentObjectStores(root), runs, artifacts, service.plans,
    )
    recovered = restarted.detail(created.session_id)
    assert recovered.session.model_dump(mode="json") == detail.session.model_dump(mode="json")
    assert [item.run_id for item in recovered.rounds] == [item.run_id for item in detail.rounds]


def test_agent_expands_registry_candidates_and_next_run_really_uses_them(tmp_path: Path) -> None:
    csv_path = tmp_path / "registry_expand_binary.csv"
    _write_classification(csv_path)
    service, runs, _artifacts, _confirmed, request = _service_for_dataset(
        tmp_path, csv_path, "macro_f1", "standard", ["logistic_regression"],
    )
    created = service.create_session(request)
    detail = service.run_multi_round(created.session_id)

    assert {item.action_type for item in detail.actions} == {"establish_baseline", "expand_model_candidates"}
    executable = {item.executable_plan_id: item for item in detail.executable_plans}
    second_round = detail.rounds[1]
    second_plan_ids = {item.id for item in executable[second_round.executable_plan_id].plan.models.included}
    second_run_ids = {item.model_id for item in runs.get_run(second_round.run_id).result.ranking}
    assert len(second_plan_ids) == 2
    assert second_run_ids == second_plan_ids
