from types import SimpleNamespace

from app.advisor.schemas import ProposedChange
from app.agent.llm_guidance import classify_non_adoption, conservative_match, normalize_proposal_deltas
from app.agent.schemas import AgentSessionCreateRequest
from app.agent.service import llm_fallback_audit
from app.llm.schemas import LLMSettingsInput
from app.llm.service import LLMService
from app.run.schemas import ExperimentMetadata
from tests.analyst.factories import make_result
from tests.agent.test_service import context


def proposed(delta_type, field, operation="review", evidence=None, value=None):
    return ProposedChange(
        change_id=f"{delta_type}-1", delta_type=delta_type, field=field,
        operation=operation, proposed_value=value, reason="test",
        evidence=evidence if evidence is not None else ["evaluation_summary"],
    )


def fake_run_start(plan, store, artifact_store, **kwargs):
    record = store.create_run(
        experiment_id=plan.experiment_name,
        experiment_plan_snapshot=plan,
        experiment_metadata=ExperimentMetadata(
            dataset_id=plan.dataset_id, task_type=plan.task.task_type,
            target=plan.target_column, group=plan.group_column,
            metric=plan.metric.primary, validation=plan.validation.strategy,
            models=[item.id for item in plan.models.included],
            search_budget=plan.trial_budget,
        ),
    )
    result = make_result(metric=plan.metric.primary, scores=(.80, .79))
    store.set_result(record.run_id, result)
    return result


def test_agent_mode_setting_falls_back_until_llm_is_available(tmp_path):
    service = LLMService(tmp_path / "llm.json")
    value = service.save(LLMSettingsInput(agent_optimization_mode="llm_guided"))
    assert value.agent_optimization_mode == "llm_guided"
    assert value.agent_mode_effective == "rule_fallback"


def test_rule_session_snapshots_rule_mode_without_llm_call(tmp_path, monkeypatch):
    agent, _runs, _confirmed, request = context(tmp_path)
    monkeypatch.setattr("app.agent.service.default_llm_service.view", lambda: SimpleNamespace(
        agent_optimization_mode="rule_based", agent_mode_effective="rule_based",
        provider_type="disabled", model="",
    ))
    session = agent.create_session(request)
    assert session.agent_optimization_mode == "rule_based"
    assert session.llm_provider is None


def test_guided_session_snapshots_provider_and_model(tmp_path, monkeypatch):
    agent, _runs, _confirmed, request = context(tmp_path)
    request = request.model_copy(update={"agent_optimization_mode": "llm_guided"})
    monkeypatch.setattr("app.agent.service.default_llm_service.view", lambda: SimpleNamespace(
        agent_optimization_mode="llm_guided", agent_mode_effective="llm_guided",
        provider_type="deepseek_glm", model="deepseek-chat",
    ))
    session = agent.create_session(request)
    assert session.agent_optimization_mode == "llm_guided"
    assert session.llm_provider == "deepseek_glm"
    assert session.llm_model == "deepseek-chat"


def test_normalizer_accepts_parameter_trial_and_registered_model_candidates():
    values = [
        proposed("adjust_model_search_space", "search_space"),
        proposed("adjust_trial_allocation", "trial_allocation", "reallocate"),
        proposed("add_candidate_model", "models", "add", value=["random_forest"]),
    ]
    expected = ["expand_model_search_space", "allocate_model_trials", "expand_model_candidates"]
    for item, action in zip(values, expected):
        result = normalize_proposal_deltas([item], allowed_actions={action}, remaining_trials=10, session_adopted_count=0)
        assert result.accepted[0]["action_type"] == action


def test_normalizer_enforces_evidence_round_and_session_limits():
    no_evidence = proposed("adjust_trial_allocation", "trial_allocation", "reallocate", evidence=[])
    denied = normalize_proposal_deltas([no_evidence], allowed_actions={"allocate_model_trials"}, remaining_trials=10, session_adopted_count=0)
    assert denied.rejected[0]["reason"] == "evidence_insufficient"
    values = [
        proposed("adjust_trial_allocation", "trial_allocation", "reallocate"),
        proposed("adjust_model_search_space", "search_space"),
    ]
    limited = normalize_proposal_deltas(values, allowed_actions={"allocate_model_trials", "expand_model_search_space"}, remaining_trials=10, session_adopted_count=0)
    assert len(limited.accepted) == 1
    assert any(item["reason"] == "round_llm_action_limit" for item in limited.rejected)
    exhausted = normalize_proposal_deltas(values, allowed_actions={"allocate_model_trials"}, remaining_trials=10, session_adopted_count=2)
    assert exhausted.accepted == []
    assert all(item["reason"] == "session_llm_action_limit" for item in exhausted.rejected)


def test_rule_conflict_requires_conservative_match():
    candidate = {"action_type": "allocate_model_trials"}
    assert conservative_match(candidate, "allocate_model_trials")
    assert not conservative_match(candidate, "increase_model_complexity")


def test_non_adoption_audit_reasons_are_precise():
    assert classify_non_adoption(policy_passed=False, adoptable_delta_count=1) == "policy_rejected"
    assert classify_non_adoption(policy_passed=True, adoptable_delta_count=0) == "no_adoptable_delta"
    assert classify_non_adoption(policy_passed=True, adoptable_delta_count=1) == "no_matching_safe_candidate"

def test_invalid_json_audit_does_not_claim_a_valid_proposal_was_not_adopted():
    code, message = llm_fallback_audit("llm_invalid_json")
    assert code == "LLM_INVALID_JSON"
    assert "返回格式异常" in message
    assert "未生成可采纳的结构化建议" in message
    assert "建议未被采纳" not in message


def test_successful_non_matching_proposal_has_distinct_audit_copy():
    code, message = llm_fallback_audit("no_matching_safe_candidate")
    assert code == "LLM_NO_MATCHING_SAFE_CANDIDATE"
    assert "已生成建议并通过安全检查" in message
    assert "未匹配本轮规则安全候选动作" in message


def test_controlled_matching_llm_delta_is_adopted_after_all_gates(tmp_path, monkeypatch):
    agent, runs, confirmed, request = context(tmp_path)
    request = request.model_copy(update={"agent_optimization_mode": "llm_guided"})
    monkeypatch.setattr("app.agent.service.default_llm_service.view", lambda: SimpleNamespace(
        agent_optimization_mode="llm_guided", agent_mode_effective="llm_guided",
        provider_type="mock_llm", model="fixed-safe-response",
    ))

    gate = SimpleNamespace(passed=True, model_dump=lambda **_: {
        "passed": True, "rule_version": "proposal-policy-v1",
        "checked_rules": ["controlled-test"], "rejection_reasons": [],
    })
    proposal = SimpleNamespace(
        proposal_id="proposal_controlled_adoption",
        provider="mock_llm",
        llm_usage={"requested": True, "used": True},
        observations=[],
        proposed_deltas=[proposed(
            "adjust_trial_allocation", "trial_allocation", "reallocate",
            evidence=["previous_run_ranking"],
        )],
        policy_gate_result=gate,
        fallback_code=None,
        fallback_reason=None,
    )
    monkeypatch.setattr("app.agent.service.start_run", fake_run_start)
    monkeypatch.setattr(
        "app.agent.service.ExperimentAdvisorService.generate",
        lambda self, *_args, **_kwargs: proposal,
    )

    session = agent.create_session(request)
    agent.transition(session.session_id, "authorized")
    first = agent.run_single_round(session.session_id)
    assert first.rounds[0].llm_guidance["llm_called"] is False

    detail = agent.run_single_round(session.session_id)
    guided_round = detail.rounds[-1]
    guidance = guided_round.llm_guidance
    assert guidance["llm_called"] is True
    assert guidance["proposal_generated"] is True
    assert guidance["policy_gate_result"]["passed"] is True
    assert guidance["adopted_by_agent"] is True
    assert guidance["accepted_delta_count"] == 1
    assert guidance["final_decision_source"] == "llm_guided"
    assert guidance["fallback_reason"] is None
    assert detail.session.llm_actions_adopted == 1

    guided_action = next(item for item in detail.actions if item.round_id == guided_round.round_id)
    assert guided_action.action_type == "allocate_model_trials"
    assert guided_action.source == "llm_guided"
    assert guided_action.proposal_id == proposal.proposal_id
    assert len(runs.list_runs()) == 2
    assert guided_round.candidate_ref is not None
    executed = next(item for item in detail.executable_plans if item.executable_plan_id == guided_round.executable_plan_id)
    assert executed.plan.target_column == confirmed.experiment_plan.target_column
    assert executed.plan.group_column == confirmed.experiment_plan.group_column
    assert executed.plan.metric == confirmed.experiment_plan.metric
    assert executed.plan.validation == confirmed.experiment_plan.validation


def test_successful_proposal_without_rule_match_is_a_conservative_fallback(tmp_path, monkeypatch):
    agent, _runs, _confirmed, request = context(tmp_path)
    request = request.model_copy(update={"agent_optimization_mode": "llm_guided"})
    monkeypatch.setattr("app.agent.service.default_llm_service.view", lambda: SimpleNamespace(
        agent_optimization_mode="llm_guided", agent_mode_effective="llm_guided",
        provider_type="mock_llm", model="fixed-safe-response",
    ))
    gate = SimpleNamespace(passed=True, model_dump=lambda **_: {
        "passed": True, "rule_version": "proposal-policy-v1",
        "checked_rules": ["controlled-test"], "rejection_reasons": [],
    })
    proposal = SimpleNamespace(
        proposal_id="proposal_controlled_mismatch",
        provider="mock_llm",
        llm_usage={"requested": True, "used": True},
        observations=[],
        proposed_deltas=[proposed(
            "adjust_model_search_space", "search_space", "expand",
            evidence=["previous_run_ranking"],
        )],
        policy_gate_result=gate,
        fallback_code=None,
        fallback_reason=None,
    )
    monkeypatch.setattr("app.agent.service.start_run", fake_run_start)
    monkeypatch.setattr(
        "app.agent.service.ExperimentAdvisorService.generate",
        lambda self, *_args, **_kwargs: proposal,
    )
    session = agent.create_session(request)
    agent.transition(session.session_id, "authorized")
    agent.run_single_round(session.session_id)
    detail = agent.run_single_round(session.session_id)
    guidance = detail.rounds[-1].llm_guidance

    assert guidance["llm_called"] is True
    assert guidance["proposal_generated"] is True
    assert guidance["policy_gate_result"]["passed"] is True
    assert guidance["adopted_by_agent"] is False
    assert guidance["not_adopted_reason"] == "no_matching_safe_candidate"
    assert guidance["fallback_reason"] == "conservative_rule_fallback"
    assert guidance["final_decision_source"] == "rule_fallback"
    assert "llm_call_failed" not in guidance.values()
    assert "llm_invalid_json" not in guidance.values()
