from app.agent.schemas import AgentRound, AgentSessionCreateRequest, ComparisonResult, DatasetRef, ExperimentGoal, GoalObjective, PermissionEnvelope
from app.agent.service import AgentService, AgentServiceError
from app.agent.store import AgentObjectStores, AgentRoundStore, AgentSessionStore, LineageStore
from app.evaluation.store import PersistentEvaluationArtifactStore
from app.run.schemas import ExperimentMetadata
from app.run.store import PersistentRunStore
from app.setup.confirmation import ConfirmedPlanStore
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.plan_store import PersistentConfirmedPlanStore
from app.setup.schemas import PlanConfirmRequest
from tests.analyst.factories import make_result
from tests.setup.factories import make_classification_summary, make_request


def context(tmp_path):
    plans = ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans"))
    summary, request = make_classification_summary(), make_request("hybrid")
    preview = plans.register_preview(build_plan_preview_v2(summary, request), request, resolve_preview_constraints(summary, request))
    confirmed = plans.confirm(preview.plan_id, PlanConfirmRequest(revision=1))
    root = tmp_path / "agent"
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    service = AgentService(AgentSessionStore(root), AgentRoundStore(root), LineageStore(root), AgentObjectStores(root), runs, artifacts, plans)
    goal = ExperimentGoal(dataset_ref=DatasetRef(dataset_id=confirmed.dataset_id, target=confirmed.experiment_plan.target_column, group=confirmed.experiment_plan.group_column), objectives=[
        GoalObjective(objective_id="required", metric="recall", operator=">=", target_value=.99, priority="required", reason="严格目标"),
        GoalObjective(objective_id="primary", metric=confirmed.experiment_plan.metric.primary, operator="maximize", priority="primary", reason="优化性能"),
    ])
    return service, runs, confirmed, AgentSessionCreateRequest(confirmed_plan_id=confirmed.plan_id, goal=goal)


def test_session_lifecycle_and_dry_run_are_persisted(tmp_path) -> None:
    service, _runs, _confirmed, request = context(tmp_path)
    session = service.create_session(request)
    assert session.status == "awaiting_authorization"
    session = service.transition(session.session_id, "authorized")
    dry = service.dry_run(session.session_id)
    assert dry.action.action_type == "establish_baseline"
    assert dry.action.permission_required == []
    assert dry.action.status == "materialized"
    assert dry.candidate_plan.permission_report["allowed"] is True
    assert dry.candidate_plan.constraint_report["valid"] is True
    assert service.detail(session.session_id).lineage


def test_multi_round_uses_run_service_boundary_and_stops(tmp_path, monkeypatch) -> None:
    service, runs, confirmed, request = context(tmp_path)
    session = service.create_session(request)

    def fake_start(plan, store, artifact_store, **kwargs):
        assert kwargs["confirmed_plan_snapshot"].plan_id == confirmed.plan_id
        assert kwargs["confirmed_plan_snapshot"].revision == confirmed.revision
        record = store.create_run(experiment_id=plan.experiment_name, experiment_plan_snapshot=plan, experiment_metadata=ExperimentMetadata(dataset_id=plan.dataset_id, task_type=plan.task.task_type, target=plan.target_column, group=plan.group_column, metric=plan.metric.primary, validation=plan.validation.strategy, models=[m.id for m in plan.models.included], search_budget=plan.trial_budget))
        result = make_result(metric=plan.metric.primary, scores=(.80, .79))
        store.set_result(record.run_id, result)
        return result

    monkeypatch.setattr("app.agent.service.start_run", fake_start)
    detail = service.run_multi_round(session.session_id)

    assert detail.session.status == "completed"
    assert detail.session.stop_resolution.primary_reason in {"no_meaningful_improvement", "budget_exhausted"}
    assert len(detail.rounds) == 3
    assert all(item.run_id for item in detail.rounds)
    plans = sorted(detail.candidate_plans, key=lambda item: item.created_at)
    assert plans[0].parent_plan_id == confirmed.plan_id
    assert plans[1].parent_plan_id == detail.rounds[0].executable_plan_id
    assert any(event.reason_code == "CANDIDATE_EVALUATED" for event in detail.lineage)
    run_count = len(runs.list_runs())
    repeated = service.run_multi_round(session.session_id)
    assert repeated.session.session_version == detail.session.session_version
    assert len(runs.list_runs()) == run_count


def test_budget_exhaustion_artifact_failure_and_restart_recovery(tmp_path, monkeypatch) -> None:
    service, runs, confirmed, request = context(tmp_path)
    request.budget = request.budget.model_copy(update={"max_rounds": 1})
    session = service.create_session(request)

    def fake_start(plan, store, artifact_store, **kwargs):
        record = store.create_run(experiment_id=plan.experiment_name, experiment_plan_snapshot=plan, experiment_metadata=ExperimentMetadata(dataset_id=plan.dataset_id, task_type=plan.task.task_type, target=plan.target_column, group=plan.group_column, metric=plan.metric.primary, validation=plan.validation.strategy, models=[m.id for m in plan.models.included], search_budget=plan.trial_budget))
        result = make_result(metric=plan.metric.primary, scores=(.80, .79))
        store.set_result(record.run_id, result)
        return result

    monkeypatch.setattr("app.agent.service.start_run", fake_start)
    detail = service.run_multi_round(session.session_id)
    assert detail.session.stop_resolution.primary_reason == "budget_exhausted"
    assert detail.session.current_best_ref.artifact_id is None
    assert detail.rounds[0].artifact_ids == []
    root = service.sessions.root.parent
    restarted = AgentService(AgentSessionStore(root), AgentRoundStore(root), LineageStore(root), AgentObjectStores(root), runs, service.artifacts, service.plans)
    assert restarted.detail(session.session_id).session.stop_resolution.primary_reason == "budget_exhausted"


def test_run_failures_stop_at_limit_and_authorization_revoke_blocks_start(tmp_path, monkeypatch) -> None:
    service, _runs, _confirmed, request = context(tmp_path)
    cancelled = service.create_session(request)
    cancelled = service.revoke(cancelled.session_id)
    assert service.run_multi_round(cancelled.session_id).session.status == "cancelled"

    active = service.create_session(request)
    def failed_start(plan, store, artifact_store, **kwargs):
        record = store.create_run(experiment_id=plan.experiment_name, experiment_plan_snapshot=plan)
        result = make_result(scores=())
        store.set_result(record.run_id, result)
        return result
    monkeypatch.setattr("app.agent.service.start_run", failed_start)
    detail = service.run_multi_round(active.session_id)
    assert detail.session.status == "failed"
    assert detail.session.stop_resolution.primary_reason == "consecutive_failures"
    assert len(detail.rounds) == 2
    assert all(action.status == "failed" for action in detail.actions)


def test_goal_target_and_runtime_budget_stop_before_another_round(tmp_path, monkeypatch) -> None:
    service, _runs, confirmed, request = context(tmp_path)
    request.goal = ExperimentGoal(
        dataset_ref=request.goal.dataset_ref,
        objectives=[GoalObjective(objective_id="primary", metric=confirmed.experiment_plan.metric.primary, operator=">=", target_value=.75, priority="primary", reason="达到目标立即停止")],
    )
    request.budget = request.budget.model_copy(update={"max_runtime_minutes": .000000001})
    session = service.create_session(request)

    def fake_start(plan, store, artifact_store, **kwargs):
        record = store.create_run(experiment_id=plan.experiment_name, experiment_plan_snapshot=plan)
        result = make_result(metric=plan.metric.primary, scores=(.80, .79))
        store.set_result(record.run_id, result)
        return result

    monkeypatch.setattr("app.agent.service.start_run", fake_start)
    detail = service.run_multi_round(session.session_id)
    assert len(detail.rounds) == 1
    assert detail.session.stop_resolution.primary_reason == "goal_achieved"

    runtime_service, _runtime_runs, runtime_confirmed, runtime_request = context(tmp_path / "runtime")
    runtime_goal = ExperimentGoal(
        dataset_ref=runtime_request.goal.dataset_ref,
        objectives=[GoalObjective(objective_id="primary", metric=runtime_confirmed.experiment_plan.metric.primary, operator="maximize", priority="primary", reason="持续优化")],
    )
    runtime_request = AgentSessionCreateRequest(confirmed_plan_id=runtime_confirmed.plan_id, goal=runtime_goal, budget=request.budget)
    runtime_session = runtime_service.create_session(runtime_request)
    monkeypatch.setattr("app.agent.service.start_run", fake_start)
    runtime_detail = runtime_service.run_multi_round(runtime_session.session_id)
    assert len(runtime_detail.rounds) == 1
    assert runtime_detail.session.stop_resolution.primary_reason == "budget_exhausted"


def test_no_meaningful_improvement_requires_two_consecutive_comparisons(tmp_path) -> None:
    service, _runs, _confirmed, request = context(tmp_path)
    created = service.create_session(request)
    service.transition(created.session_id, "authorized")
    service.transition(created.session_id, "initializing")
    running = service.transition(created.session_id, "running")
    comparison = ComparisonResult(comparable=True, required_objectives_satisfied=False, primary_delta=0, promotion_decision="keep_current")
    first = AgentRound(session_id=created.session_id, round_number=1, status="completed", round_objective="优化一", comparison_result=comparison)
    second = AgentRound(session_id=created.session_id, round_number=2, status="completed", round_objective="优化二", comparison_result=comparison)
    service.rounds.save(first.round_id, first); service.rounds.save(second.round_id, second)
    running = service.sessions.update(running.model_copy(update={"budget_consumption": running.budget_consumption.model_copy(update={"rounds_used": 2})}), running.session_version)
    stop = service._stop(running)
    assert stop is not None
    assert stop.primary_reason == "no_meaningful_improvement"
    assert stop.evidence == [first.round_id, second.round_id]


def test_permission_envelope_is_preserved_and_limits_candidate_actions(tmp_path, monkeypatch) -> None:
    service, _runs, _confirmed, request = context(tmp_path)
    request.permission_envelope = PermissionEnvelope(
        mutable_fields=["models"],
        allowed_actions=["establish_baseline", "remove_low_value_model"],
    )
    session = service.create_session(request)
    assert session.authorization.permission_envelope.mutable_fields == ["models"]

    def fake_start(plan, store, artifact_store, **kwargs):
        record = store.create_run(experiment_id=plan.experiment_name, experiment_plan_snapshot=plan)
        result = make_result(metric=plan.metric.primary, scores=(.80, .79))
        store.set_result(record.run_id, result)
        return result

    monkeypatch.setattr("app.agent.service.start_run", fake_start)
    detail = service.run_multi_round(session.session_id)
    assert {item.action_type for item in detail.actions} == {"establish_baseline", "remove_low_value_model"}


def test_repeated_dry_run_is_idempotent_and_missing_permission_is_rejected(tmp_path) -> None:
    service, _runs, _confirmed, request = context(tmp_path)
    session = service.create_session(request)
    service.transition(session.session_id, "authorized")
    first = service.dry_run(session.session_id)
    repeated = service.dry_run(session.session_id)
    assert repeated.round.round_id == first.round.round_id
    assert repeated.action.action_id == first.action.action_id

    service2, _runs2, _confirmed2, request2 = context(tmp_path / "denied")
    request2.permission_envelope = PermissionEnvelope(mutable_fields=["models"], allowed_actions=["remove_low_value_model"])
    denied = service2.create_session(request2)
    service2.transition(denied.session_id, "authorized")
    try:
        service2.dry_run(denied.session_id)
        raise AssertionError("baseline action without permission should be rejected")
    except AgentServiceError as exc:
        assert exc.code == "AUTHORIZATION_REQUIRED"


def test_authorized_session_executes_existing_dry_run_without_duplicate_action(tmp_path, monkeypatch) -> None:
    service, _runs, _confirmed, request = context(tmp_path)
    session = service.create_session(request)
    service.transition(session.session_id, "authorized")
    dry = service.dry_run(session.session_id)

    def fake_start(plan, store, artifact_store, **kwargs):
        record = store.create_run(experiment_id=plan.experiment_name, experiment_plan_snapshot=plan)
        result = make_result(metric=plan.metric.primary, scores=(.80, .79))
        store.set_result(record.run_id, result)
        return result

    monkeypatch.setattr("app.agent.service.start_run", fake_start)
    detail = service.run_single_round(session.session_id)

    assert detail.rounds[0].round_id == dry.round.round_id
    assert detail.actions[0].action_id == dry.action.action_id
    assert detail.actions[0].status == "consumed"


def test_single_round_boundary_stops_before_generating_a_duplicate_action(tmp_path, monkeypatch) -> None:
    service, _runs, _confirmed, request = context(tmp_path)
    session = service.create_session(request)
    service.transition(session.session_id, "authorized")

    def fake_start(plan, store, artifact_store, **kwargs):
        record = store.create_run(experiment_id=plan.experiment_name, experiment_plan_snapshot=plan)
        result = make_result(metric=plan.metric.primary, scores=(.80, .79))
        store.set_result(record.run_id, result)
        return result

    monkeypatch.setattr("app.agent.service.start_run", fake_start)
    service.run_single_round(session.session_id)
    second = service.run_single_round(session.session_id)
    assert len(second.rounds) == 2
    assert len(second.actions) == 2

    third = service.run_single_round(session.session_id)
    assert len(third.rounds) == 3
    stopped = service.run_single_round(session.session_id)

    assert stopped.session.status == "completed"
    assert stopped.session.stop_resolution.primary_reason in {"no_meaningful_improvement", "budget_exhausted"}
    assert len(stopped.rounds) == 3
    assert len(stopped.actions) == 3


def test_round_does_not_start_when_estimated_trials_exceed_remaining_authorization(tmp_path, monkeypatch) -> None:
    service, runs, _confirmed, request = context(tmp_path)
    request.budget = request.budget.model_copy(update={"max_total_trials": 1})
    session = service.create_session(request)
    service.transition(session.session_id, "authorized")
    called = False

    def forbidden_start(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("Run must not start after the trial budget gate closes.")

    monkeypatch.setattr("app.agent.service.start_run", forbidden_start)
    detail = service.run_single_round(session.session_id)

    assert called is False
    assert runs.list_runs() == []
    assert detail.session.status == "completed"
    assert detail.session.stop_resolution.primary_reason == "budget_exhausted"
    assert detail.session.budget_consumption.trials_used == 0
    assert detail.rounds[-1].status == "cancelled"
    assert detail.rounds[-1].run_id is None
    assert any(event.reason_code == "BUDGET_EXHAUSTED_BEFORE_RUN" for event in detail.lineage)


def test_goal_group_must_match_confirmed_plan(tmp_path) -> None:
    service, _runs, _confirmed, request = context(tmp_path)
    request.goal = request.goal.model_copy(update={
        "dataset_ref": request.goal.dataset_ref.model_copy(update={"group": "unauthorized_group"}),
    })
    try:
        service.create_session(request)
        raise AssertionError("mismatched group must be blocked before authorization")
    except AgentServiceError as exc:
        assert exc.code == "GOAL_DATASET_MISMATCH"


def test_same_metric_target_does_not_block_improved_candidate_promotion(tmp_path) -> None:
    service, _runs, _confirmed, request = context(tmp_path)
    request.goal = ExperimentGoal(
        dataset_ref=request.goal.dataset_ref,
        objectives=[
            GoalObjective(objective_id="required", metric="macro_f1", operator=">=", target_value=.99, priority="required", reason="兼容旧目标协议"),
            GoalObjective(objective_id="primary", metric="macro_f1", operator="maximize", priority="primary", reason="优化性能"),
        ],
    )
    created = service.create_session(request)
    from app.agent.schemas import CandidateReference
    current = CandidateReference(
        session_id=created.session_id, round_id="round_base", dataset_ref=request.goal.dataset_ref,
        plan_id="plan_base", run_id="run_base", model_id="logistic_regression", artifact_id="artifact_base",
        metric="macro_f1", metric_direction="maximize", validation="stratified_kfold", primary_score=.80,
        required_objectives_satisfied=False,
    )
    running = service.sessions.update(created.model_copy(update={"current_best_ref": current.model_copy(update={"reference_type": "current_best"})}), created.session_version)
    candidate = current.model_copy(update={
        "reference_type": "candidate", "reference_id": "candidate_improved", "round_id": "round_next",
        "run_id": "run_next", "artifact_id": "artifact_next", "primary_score": .82,
    })

    comparison = service._compare(running, candidate)

    assert comparison.promotion_decision == "promote"
    assert comparison.required_objectives_satisfied is False
    assert any("仍可晋升为当前最佳" in reason for reason in comparison.reasons)
