from datetime import datetime, timezone
from pathlib import Path
from statistics import pstdev
from typing import Optional

import pandas as pd

from app.agent.schemas import (
    AgentAction, AgentAuthorization, AgentDecision, AgentDryRunResponse, AgentRound,
    AgentSession, AgentSessionCreateRequest, AgentSessionDetail, BaselineReference,
    CandidatePlan, CandidateReference, ComparisonResult, ExecutablePlan, LineageEvent,
    GuardrailResult, MinorityOptimizationDelta, ParetoCandidateSummary, PermissionEnvelope, PlanDelta, StopResolution, TrialAllocationDelta, VersionRef,
)
from app.agent.store import (
    AgentObjectStores, AgentRoundStore, AgentSessionStore, LineageStore,
    default_lineage_store, default_object_stores, default_round_store, default_session_store,
)
from app.evaluation.store import PersistentEvaluationArtifactStore, default_evaluation_artifact_store
from app.optimization.service import OptimizationAdvisorService
from app.planner.constraint_validator import validate_plan_constraints
from app.planner.constraints import ResolvedExperimentConstraints, ResolvedFieldConstraint
from app.planner.plan_compiler import compile_plan
from app.planner.plan_validator import validate_plan
from app.planner.schemas import PlanModel, PlanReason
from app.automl.model_registry import get_model_spec, list_model_specs
from app.automl.search_space import iter_param_grid
from app.automl.parameter_space import (
    boundary_expansion, complexity_adjustment, default_parameter_space, narrow_around_best,
    get_parameter_protocol, grid_size,
)
from app.agent.multi_objective import classification_objective_metrics, objective_value, threshold_satisfied
from app.agent.class_imbalance import propose_oof_threshold, supports_class_weight, supports_threshold_tuning
from app.agent.llm_guidance import classify_non_adoption, conservative_match, normalize_proposal_deltas
from app.advisor.schemas import SuggestionRequest
from app.advisor.service import ExperimentAdvisorService
from app.llm.service import default_llm_service
from app.results.context_store import default_results_context_store
from app.run.schemas import RunStatus
from app.run.service import start_run
from app.run.store import PersistentRunStore, default_run_store
from app.setup.confirmation import ConfirmedPlanStore, confirmed_plan_store
from app.setup.dataset_context import load_dataset_summary


def now(): return datetime.now(timezone.utc)

def llm_fallback_audit(reason: str) -> tuple[str, str]:
    return {
        "llm_not_configured": (
            "LLM_NOT_CONFIGURED",
            "DeepSeek 尚未配置，本轮未调用 DeepSeek，已使用规则自动优化。",
        ),
        "llm_unavailable": (
            "LLM_UNAVAILABLE",
            "DeepSeek 当前不可用，本轮未获得结构化建议，已使用规则自动优化。",
        ),
        "llm_call_failed": (
            "LLM_CALL_FAILED",
            "DeepSeek 调用失败，本轮未生成结构化建议，已安全回退规则自动优化。",
        ),
        "llm_timeout": (
            "LLM_TIMEOUT",
            "DeepSeek 调用超时，本轮未生成结构化建议，已安全回退规则自动优化。",
        ),
        "llm_invalid_json": (
            "LLM_INVALID_JSON",
            "DeepSeek 返回格式异常，未生成可采纳的结构化建议；系统已安全回退，并采用规则自动优化。",
        ),
        "llm_invalid_schema": (
            "LLM_INVALID_SCHEMA",
            "DeepSeek 已返回 JSON，但 Proposal 字段不符合协议；系统已安全回退，并采用规则自动优化。",
        ),
        "policy_rejected": (
            "LLM_POLICY_REJECTED",
            "DeepSeek 已生成建议，但未通过安全检查；本轮已使用规则自动优化。",
        ),
        "no_adoptable_delta": (
            "LLM_NO_ADOPTABLE_DELTA",
            "DeepSeek 已生成建议并通过安全检查，但建议中没有可被 Agent 采纳的动作；本轮已使用规则自动优化。",
        ),
        "no_matching_safe_candidate": (
            "LLM_NO_MATCHING_SAFE_CANDIDATE",
            "DeepSeek 已生成建议并通过安全检查，但未匹配本轮规则安全候选动作；本轮已使用规则自动优化。",
        ),
    }.get(
        reason,
        (
            "LLM_CONSERVATIVE_FALLBACK",
            "DeepSeek 建议未进入执行链路，本轮已按保守策略使用规则自动优化。",
        ),
    )


class AgentServiceError(ValueError):
    def __init__(self, code: str, message: str, status_code: int = 409):
        super().__init__(message); self.code = code; self.status_code = status_code


class AgentService:
    CLEAR_MODEL_GAP = 0.02
    MAX_CV_STD_WORSENING = 0.02
    def __init__(self, sessions: AgentSessionStore = default_session_store, rounds: AgentRoundStore = default_round_store, lineage: LineageStore = default_lineage_store, objects: AgentObjectStores = default_object_stores, runs: PersistentRunStore = default_run_store, artifacts: PersistentEvaluationArtifactStore = default_evaluation_artifact_store, plans: ConfirmedPlanStore = confirmed_plan_store):
        self.sessions, self.rounds, self.lineage, self.objects = sessions, rounds, lineage, objects
        self.runs, self.artifacts, self.plans = runs, artifacts, plans

    def create_session(self, request: AgentSessionCreateRequest) -> AgentSession:
        persisted = self.plans.get_latest_record(request.confirmed_plan_id)
        if persisted.status != "confirmed":
            raise AgentServiceError(
                "PLAN_ALREADY_USED",
                "当前实验已进入运行阶段，已确认方案不可修改。请基于当前实验创建新的实验草案。",
            )
        confirmed = persisted.to_confirmed_plan()
        if confirmed is None:
            raise AgentServiceError("CONFIRMED_PLAN_REQUIRED", "自主优化必须基于已确认的实验方案。")
        plan = confirmed.experiment_plan
        if (
            request.goal.dataset_ref.dataset_id != plan.dataset_id
            or request.goal.dataset_ref.target != plan.target_column
            or request.goal.dataset_ref.group != (plan.group_column or None)
        ):
            raise AgentServiceError("GOAL_DATASET_MISMATCH", "实验目标与已确认方案的数据语义不一致。", 422)
        permission = request.permission_envelope
        if confirmed.experiment_control.mode == "expert":
            permission = permission.model_copy(update={"mutable_fields": [], "allowed_actions": ["establish_baseline"]})
        authorization = AgentAuthorization(
            goal_ref=VersionRef(id=request.goal.goal_id, revision=request.goal.revision), confirmed_plan_id=request.confirmed_plan_id,
            dataset_scope=request.goal.dataset_ref, approval_policy=request.approval_policy,
            control_mode=confirmed.experiment_control.mode, budget_grant=request.budget,
            permission_envelope=permission,
        )
        llm_settings = default_llm_service.view()
        requested_mode = request.agent_optimization_mode or llm_settings.agent_optimization_mode
        effective_mode = "llm_guided" if requested_mode == "llm_guided" and llm_settings.agent_mode_effective == "llm_guided" else "rule_based"
        session = AgentSession(
            status="awaiting_authorization", goal=request.goal, authorization=authorization,
            confirmed_plan_id=request.confirmed_plan_id, agent_optimization_mode=effective_mode,
            llm_provider=llm_settings.provider_type if requested_mode == "llm_guided" else None,
            llm_model=llm_settings.model if requested_mode == "llm_guided" else None,
        )
        self.sessions.save(session.session_id, session)
        self._event(session, None, "session_created", "session", session.session_id, "user", "SESSION_CREATED", "已创建自主优化Session，等待用户授权。")
        if requested_mode == "llm_guided" and effective_mode == "rule_based":
            code, message = llm_fallback_audit("llm_unavailable")
            self._event(session, None, "llm_guidance_fallback", "session", session.session_id, "system", code, message)
        return session

    def transition(self, session_id: str, target: str, expected_version: Optional[int] = None) -> AgentSession:
        session = self._session(session_id)
        if expected_version is not None and session.session_version != expected_version:
            raise AgentServiceError("SESSION_VERSION_CONFLICT", "Session已被更新，请刷新后重试。")
        if session.status == target:
            return session
        allowed = {
            "awaiting_authorization": {"authorized", "cancelled"}, "authorized": {"initializing", "cancelled"},
            "initializing": {"running", "failed", "cancelled"}, "running": {"paused", "completed", "failed", "cancelled"},
            "paused": {"running", "cancelled"},
        }
        if target not in allowed.get(session.status, set()):
            raise AgentServiceError("INVALID_SESSION_TRANSITION", f"不允许从{session.status}转换到{target}。")
        updates = {"status": target}
        if target == "running" and session.started_at is None: updates["started_at"] = now()
        if target == "paused": updates["paused_at"] = now()
        if target in {"completed", "failed", "cancelled"}: updates["ended_at"] = now()
        updated = self.sessions.update(session.model_copy(update=updates), session.session_version)
        self._event(updated, None, "session_status_changed", "session", session_id, "user" if target in {"authorized", "paused", "cancelled"} else "system", target.upper(), f"Session状态更新为{target}。")
        return updated

    def revoke(self, session_id: str) -> AgentSession:
        session = self._session(session_id)
        auth = session.authorization.model_copy(update={"status": "revoked", "revoked_at": now()})
        updated = self.sessions.update(session.model_copy(update={"authorization": auth, "status": "cancelled", "ended_at": now(), "stop_resolution": StopResolution(primary_reason="authorization_revoked", terminal=True)}), session.session_version)
        self._event(updated, None, "authorization_revoked", "authorization", auth.authorization_id, "user", "AUTHORIZATION_REVOKED", "用户撤销Agent授权。")
        return updated

    def dry_run(self, session_id: str) -> AgentDryRunResponse:
        session = self._session(session_id)
        if session.status not in {"authorized", "initializing", "running", "paused"}:
            raise AgentServiceError("SESSION_NOT_AUTHORIZED", "Session尚未授权。")
        existing = self.rounds.list_session(session_id)
        ready = existing[-1] if existing and existing[-1].status == "ready" and existing[-1].run_id is None else None
        if ready is not None:
            decision = self.objects.decisions.get(ready.decision_ids[0]) if ready.decision_ids else None
            action = self.objects.actions.get(ready.action_ids[0]) if ready.action_ids else None
            candidate = self.objects.candidate_plans.get(ready.candidate_plan_id) if ready.candidate_plan_id else None
            if decision is not None and action is not None and candidate is not None:
                return AgentDryRunResponse(session=session, round=ready, decision=decision, action=action, candidate_plan=candidate)
        plan, parent_plan_id = self._parent_plan(session)
        number = len(self.rounds.list_session(session_id)) + 1
        round_value = AgentRound(session_id=session_id, round_number=number, round_objective="建立基线实验" if number == 1 else "基于当前最佳结果生成优化候选")
        decision, action, candidate = self._candidate(session, round_value, plan, parent_plan_id)
        round_value, decision, action = self._guide_candidate(session, round_value, decision, action, candidate, parent_plan_id)
        self.rounds.save(round_value.round_id, round_value.model_copy(update={"status": "ready", "decision_ids": [decision.decision_id], "action_ids": [action.action_id], "candidate_plan_id": candidate.candidate_plan_id}))
        self.objects.decisions.save(decision.decision_id, decision); self.objects.actions.save(action.action_id, action); self.objects.candidate_plans.save(candidate.candidate_plan_id, candidate)
        self._event(session, round_value.round_id, "decision_created", "decision", decision.decision_id, "rule_agent", "DECISION_CREATED", decision.reason, decision.insight_ids)
        self._event(session, round_value.round_id, "action_created", "action", action.action_id, "rule_agent", "ACTION_AUTHORIZED", f"动作{action.action_type}已通过权限检查。", decision.insight_ids)
        self._event(session, round_value.round_id, "candidate_plan_created", "candidate_plan", candidate.candidate_plan_id, "rule_agent", "DRY_RUN_READY", "候选方案已通过权限和约束检查，尚未执行训练。", [action.action_id])
        return AgentDryRunResponse(session=session, round=self.rounds.get(round_value.round_id), decision=decision, action=action, candidate_plan=candidate)

    def run_single_round(self, session_id: str) -> AgentSessionDetail:
        session = self._session(session_id)
        if session.status == "authorized":
            session = self.transition(session_id, "initializing")
            session = self.transition(session_id, "running")
        # The frontend uses this single-round boundary to report live progress.
        # Re-evaluate terminal conditions here as well as in run_multi_round so a
        # satisfied goal or exhausted budget cannot generate one extra action.
        stop = self._stop(session)
        if stop:
            terminal_status = "failed" if stop.primary_reason in {"execution_failed", "consecutive_failures"} else "completed"
            session = self.sessions.update(
                session.model_copy(update={"status": terminal_status, "stop_resolution": stop, "ended_at": now()}),
                session.session_version,
            )
            self._event(
                session,
                session.current_round_id,
                "session_stopped",
                "session",
                session_id,
                "system",
                stop.primary_reason.upper(),
                f"Session stopped: {stop.primary_reason}.",
                stop.evidence,
            )
            return self.detail(session_id)
        if session.status != "running": raise AgentServiceError("SESSION_NOT_RUNNING", "Session当前不能执行Round。")
        persisted_plan = self.plans.get_latest_record(session.confirmed_plan_id)
        if persisted_plan.status == "confirmed":
            self.plans.transition_status(
                persisted_plan.plan_id, persisted_plan.revision, "confirmed", "running"
            )
        existing = self.rounds.list_session(session_id)
        ready = existing[-1] if existing and existing[-1].status == "ready" and existing[-1].run_id is None else None
        if ready is not None:
            round_value = ready
            candidate = self.objects.candidate_plans.get(ready.candidate_plan_id)
            if candidate is None: raise AgentServiceError("CANDIDATE_PLAN_MISSING", "Dry Run候选方案不可用。", 500)
        else:
            try:
                dry = self.dry_run(session_id)
                round_value, candidate = dry.round, dry.candidate_plan
            except AgentServiceError as exc:
                if exc.code not in {"NO_VALID_ACTION", "DUPLICATE_ACTION"}:
                    raise
                current = self._session(session_id)
                stop = StopResolution(primary_reason="no_valid_action", terminal=True, evidence=[str(exc)])
                current = self.sessions.update(current.model_copy(update={"status": "completed", "stop_resolution": stop, "ended_at": now()}), current.session_version)
                self._event(current, current.current_round_id, "session_stopped", "session", session_id, "system", "NO_VALID_ACTION", str(exc))
                return self.detail(session_id)
        try:
            executable = self._compile(candidate)
        except AgentServiceError as exc:
            if round_value.llm_guidance and round_value.llm_guidance.get("candidate_delta"):
                reason = "validator_rejected" if exc.code == "PLAN_VALIDATION_FAILED" else "compiler_rejected"
                round_value = self._set_guidance_fallback(round_value, reason)
            raise
        except Exception:
            if round_value.llm_guidance and round_value.llm_guidance.get("candidate_delta"):
                round_value = self._set_guidance_fallback(round_value, "compiler_rejected")
            raise
        if candidate.plan_deltas:
            candidate = candidate.model_copy(update={
                "plan_deltas": [item.model_copy(update={"compiler_result": "passed"}) for item in candidate.plan_deltas],
            })
            self.objects.candidate_plans.save(candidate.candidate_plan_id, candidate)
        # LLM guidance may update failure counters while the candidate is prepared.
        # Always use the latest Session version for the budget gate and terminal audit update.
        session = self._session(session_id)
        estimated_trials = self._estimated_trials(executable)
        remaining_trials = session.authorization.budget_grant.max_total_trials - session.budget_consumption.trials_used
        if estimated_trials > remaining_trials:
            if round_value.llm_guidance and round_value.llm_guidance.get("candidate_delta"):
                round_value = self._set_guidance_fallback(round_value, "budget_rejected")
            return self._stop_before_run_for_budget(
                session,
                round_value,
                required_trials=estimated_trials,
                remaining_trials=remaining_trials,
            )
        if round_value.llm_guidance and round_value.llm_guidance.get("candidate_delta"):
            guidance = {
                **round_value.llm_guidance,
                "adopted_by_agent": True,
                "not_adopted_reason": None,
                "fallback_reason": None,
                "rule_fallback": False,
                "final_decision_source": "llm_guided",
            }
            round_value = round_value.model_copy(update={"llm_guidance": guidance})
            self.rounds.save(round_value.round_id, round_value)
            current = self._session(session_id)
            session = self.sessions.update(current.model_copy(update={
                "llm_actions_adopted": min(2, current.llm_actions_adopted + 1),
                "llm_consecutive_failures": 0,
            }), current.session_version)
            try:
                ExperimentAdvisorService(runs=self.runs, plans=self.plans).mark_auto_adopted(guidance["proposal_id"])
            except Exception:
                pass
            self._event(session, round_value.round_id, "llm_delta_adopted", "proposal", guidance["proposal_id"], "llm_guided", "LLM_DELTA_ADOPTED", "LLM Proposal 已通过 Policy Gate、权限、Validator、Compiler 与预算检查，由 Agent 自动采纳。", [guidance["candidate_delta"]["change_id"]])
        self.objects.executable_plans.save(executable.executable_plan_id, executable)
        for action_id in round_value.action_ids:
            action_value = self.objects.actions.get(action_id)
            if action_value: self.objects.actions.save(action_id, action_value.model_copy(update={"status": "consumed"}))
        validation_folds = self._validation_fold_count(executable)
        self._event(
            session, round_value.round_id, "plan_compiled", "executable_plan", executable.executable_plan_id,
            "compiler", "PLAN_COMPILED",
            f"候选方案已通过约束与执行检查；预计 {estimated_trials} 个 Trial、{validation_folds} 个验证 Fold，约 {estimated_trials * validation_folds} 次模型训练。",
            [candidate.candidate_plan_id],
        )
        round_value = round_value.model_copy(update={"status": "running", "executable_plan_id": executable.executable_plan_id, "started_at": now()})
        self.rounds.save(round_value.round_id, round_value)
        before = {item.run_id for item in self.runs.list_runs()}
        confirmed_plan = self._confirmed_plan(session)
        result = start_run(
            executable.plan,
            store=self.runs,
            artifact_store=self.artifacts,
            plan_id=session.confirmed_plan_id,
            plan_revision=confirmed_plan.revision,
            control_mode=session.authorization.control_mode,
            execution_mode="agent_optimization",
            confirmed_at=session.authorization.authorized_at,
            confirmed_plan_snapshot=confirmed_plan,
        )
        created = [item for item in self.runs.list_runs() if item.run_id not in before]
        if not created: raise AgentServiceError("RUN_RECORD_MISSING", "Run Service未生成运行记录。", 500)
        record = max(created, key=lambda item: item.created_at)
        self._event(session, round_value.round_id, "run_executed", "run", record.run_id, "engine", "RUN_EXECUTED", "Executable Plan已通过现有Run Service执行。", [executable.executable_plan_id])
        try: default_results_context_store.set(record.run_id, executable.plan, load_dataset_summary(executable.plan.dataset_id))
        except Exception: default_results_context_store.set(record.run_id, executable.plan, None)
        round_value = round_value.model_copy(update={"run_id": record.run_id, "status": "analyzing"})
        self.rounds.save(round_value.round_id, round_value)
        if result.status != "completed" or not result.best_model:
            return self._round_failed(session, round_value, "run_failed")
        candidate_ref = self._reference(session, round_value, executable, record)
        comparison = self._compare(session, candidate_ref)
        is_first = session.baseline_ref is None
        round_trials = self._trial_count(record)
        # Session time budget is wall-clock runtime, not only the winning trial's
        # fit time. This guarantees that a completed synchronous round consumes
        # the real time that determines whether another round may start.
        round_runtime = max(0.0, (now() - (round_value.started_at or now())).total_seconds() / 60)
        updates = {
            "status": "completed", "candidate_ref": candidate_ref, "comparison_result": comparison,
            "became_current_best": is_first or comparison.promotion_decision == "promote",
            "end_reason": "candidate_promoted" if is_first or comparison.promotion_decision == "promote" else "candidate_rejected", "ended_at": now(),
            "artifact_ids": [candidate_ref.artifact_id] if candidate_ref.artifact_id else [],
            "trials_consumed": round_trials, "runtime_minutes": round_runtime,
        }
        self.rounds.save(round_value.round_id, round_value.model_copy(update=updates))
        session = self._session(session_id)
        consumption = session.budget_consumption.model_copy(update={
            "rounds_used": session.budget_consumption.rounds_used + 1,
            "trials_used": session.budget_consumption.trials_used + round_trials,
            "runtime_minutes": session.budget_consumption.runtime_minutes + round_runtime,
            "consecutive_failures": 0,
        })
        session_updates = {"current_round_id": round_value.round_id, "round_ids": [*session.round_ids, round_value.round_id], "budget_consumption": consumption}
        if is_first:
            session_updates["baseline_ref"] = self._baseline(candidate_ref)
            session_updates["current_best_ref"] = candidate_ref.model_copy(update={"reference_type": "current_best"})
        elif comparison.promotion_decision == "promote": session_updates["current_best_ref"] = candidate_ref.model_copy(update={"reference_type": "current_best"})
        session = self.sessions.update(session.model_copy(update=session_updates), session.session_version)
        self._event(session, round_value.round_id, "round_completed", "run", record.run_id, "engine", "CANDIDATE_EVALUATED", f"本轮最佳模型为{result.best_model}，已完成候选比较。", [candidate_ref.reference_id])
        return self.detail(session_id)

    def run_multi_round(self, session_id: str) -> AgentSessionDetail:
        session = self._session(session_id)
        if session.status in {"completed", "failed", "cancelled"}:
            return self.detail(session_id)
        if session.status == "awaiting_authorization": session = self.transition(session_id, "authorized")
        while True:
            session = self._session(session_id)
            stop = self._stop(session)
            if stop:
                terminal_status = "failed" if stop.primary_reason in {"execution_failed", "consecutive_failures"} else "completed"
                session = self.sessions.update(session.model_copy(update={"status": terminal_status, "stop_resolution": stop, "ended_at": now()}), session.session_version)
                self._event(session, session.current_round_id, "session_stopped", "session", session_id, "system", stop.primary_reason.upper(), f"Session停止：{stop.primary_reason}。", stop.evidence)
                break
            try:
                result = self.run_single_round(session_id)
                if result.session.status in {"completed", "failed", "cancelled"}:
                    break
            except AgentServiceError as exc:
                if exc.code != "NO_VALID_ACTION":
                    raise
                session = self._session(session_id)
                stop = StopResolution(primary_reason="no_valid_action", terminal=True, evidence=[str(exc)])
                session = self.sessions.update(session.model_copy(update={"status": "completed", "stop_resolution": stop, "ended_at": now()}), session.session_version)
                self._event(session, session.current_round_id, "session_stopped", "session", session_id, "system", "NO_VALID_ACTION", str(exc))
                break
        return self.detail(session_id)

    def detail(self, session_id: str):
        session = self._session(session_id); round_values = self.rounds.list_session(session_id)
        ids = {item.round_id for item in round_values}
        return AgentSessionDetail(
            session=session, rounds=round_values,
            decisions=[item for item in self.objects.decisions.list() if item.round_id in ids],
            actions=[item for item in self.objects.actions.list() if item.round_id in ids],
            candidate_plans=[item for item in self.objects.candidate_plans.list() if item.round_id in ids],
            executable_plans=[item for item in self.objects.executable_plans.list() if any(r.executable_plan_id == item.executable_plan_id for r in round_values)],
            lineage=self.lineage.list_session(session_id),
            pareto_summary=self._pareto_summary(session, round_values),
        )

    def _guide_candidate(self, session, round_value, decision, action, candidate, parent_plan_id):
        if session.agent_optimization_mode != "llm_guided" or session.llm_guidance_disabled:
            return round_value, decision, action
        evidence_run_id = self._candidate_evidence_run_id(session, parent_plan_id)
        if not evidence_run_id:
            guidance = {
                "llm_called": False, "proposal_generated": False,
                "proposal_id": None, "proposal_summary": [],
                "policy_gate_result": {"passed": False, "rejection_reasons": ["evidence_insufficient"]},
                "accepted_deltas": [], "rejected_deltas": [],
                "accepted_delta_count": 0, "rejected_delta_count": 0,
                "adopted_by_agent": False,
                "not_adopted_reason": "evidence_insufficient",
                "fallback_reason": "conservative_rule_fallback",
                "rule_fallback": True,
                "final_decision_source": "rule_fallback",
            }
            return round_value.model_copy(update={"llm_guidance": guidance}), decision, action
        advisor = ExperimentAdvisorService(runs=self.runs, plans=self.plans)
        proposal = None
        try:
            proposal = advisor.generate(evidence_run_id, SuggestionRequest(mode="llm"))
            if not proposal.llm_usage.get("used"):
                guidance = {
                    "llm_called": True, "proposal_generated": False,
                    "proposal_id": proposal.proposal_id,
                    "proposal_summary": [item.message for item in proposal.observations],
                    "policy_gate_result": {
                        "passed": False,
                        "rule_version": "proposal-policy-v1",
                        "checked_rules": [],
                        "rejection_reasons": [
                            getattr(proposal, "fallback_code", None) or "llm_unavailable"
                        ],
                    },
                    "accepted_deltas": [], "rejected_deltas": [],
                    "accepted_delta_count": 0, "rejected_delta_count": 0,
                    "adopted_by_agent": False,
                    "not_adopted_reason": getattr(proposal, "fallback_code", None) or "llm_unavailable",
                    "fallback_reason": getattr(proposal, "fallback_code", None) or "llm_unavailable",
                    "rule_fallback": True,
                    "final_decision_source": "rule_fallback",
                }
                fallback_reason = getattr(proposal, "fallback_code", None) or "llm_unavailable"
                code, message = llm_fallback_audit(fallback_reason)
                self._event(session, round_value.round_id, "llm_guidance_fallback", "proposal", proposal.proposal_id, "system", code, message, [proposal.proposal_id])
                self._record_llm_failure(session)
                return round_value.model_copy(update={"llm_guidance": guidance}), decision, action
            remaining = session.authorization.budget_grant.max_total_trials - session.budget_consumption.trials_used
            normalized = normalize_proposal_deltas(
                proposal.proposed_deltas,
                allowed_actions=set(session.authorization.permission_envelope.allowed_actions),
                remaining_trials=max(0, remaining),
                session_adopted_count=session.llm_actions_adopted,
            )
            selected = next((item for item in normalized.accepted if conservative_match(item, action.action_type)), None)
            rejected = list(normalized.rejected)
            for item in normalized.accepted:
                if item is not selected:
                    rejected.append({**item, "reason": "rule_conflict_conservative_fallback"})
            if not proposal.policy_gate_result.passed or selected is None:
                reason = classify_non_adoption(
                    policy_passed=proposal.policy_gate_result.passed,
                    adoptable_delta_count=len(normalized.accepted),
                )
                guidance = {
                    "llm_called": True, "proposal_generated": True,
                    "proposal_id": proposal.proposal_id,
                    "proposal_summary": [item.message for item in proposal.observations],
                    "policy_gate_result": proposal.policy_gate_result.model_dump(mode="json"),
                    "accepted_deltas": [], "rejected_deltas": rejected,
                    "accepted_delta_count": 0, "rejected_delta_count": len(rejected),
                    "adopted_by_agent": False,
                    "not_adopted_reason": reason,
                    "fallback_reason": "conservative_rule_fallback",
                    "rule_fallback": True,
                    "final_decision_source": "rule_fallback",
                }
                code, message = llm_fallback_audit(reason)
                self._event(session, round_value.round_id, "llm_guidance_fallback", "proposal", proposal.proposal_id, "system", code, message, [proposal.proposal_id])
                return round_value.model_copy(update={"llm_guidance": guidance}), decision, action
            guidance = {
                "llm_called": True, "proposal_generated": True,
                "proposal_id": proposal.proposal_id,
                "proposal_summary": [item.message for item in proposal.observations],
                "policy_gate_result": proposal.policy_gate_result.model_dump(mode="json"),
                "candidate_delta": selected, "accepted_deltas": [selected],
                "rejected_deltas": rejected,
                "accepted_delta_count": 1, "rejected_delta_count": len(rejected),
                "adopted_by_agent": False,
                "not_adopted_reason": None,
                "fallback_reason": None,
                "rule_fallback": False,
                "final_decision_source": "llm_guided",
            }
            return (
                round_value.model_copy(update={"llm_guidance": guidance}),
                decision.model_copy(update={"source": "llm_guided"}),
                action.model_copy(update={
                    "source": "llm_guided", "provider": proposal.provider,
                    "proposal_id": proposal.proposal_id,
                }),
            )
        except Exception:
            proposal_generated = proposal is not None
            reason = "no_adoptable_delta" if proposal_generated else "llm_call_failed"
            guidance = {
                "llm_called": True,
                "proposal_generated": proposal_generated,
                "proposal_id": getattr(proposal, "proposal_id", None),
                "proposal_summary": [
                    item.message for item in getattr(proposal, "observations", [])
                ],
                "policy_gate_result": (
                    proposal.policy_gate_result.model_dump(mode="json")
                    if proposal_generated
                    else {"passed": False, "rejection_reasons": ["llm_error"]}
                ),
                "accepted_deltas": [], "rejected_deltas": [],
                "accepted_delta_count": 0, "rejected_delta_count": 0,
                "adopted_by_agent": False,
                "not_adopted_reason": reason,
                "fallback_reason": "conservative_rule_fallback" if proposal_generated else reason,
                "rule_fallback": True,
                "final_decision_source": "rule_fallback",
            }
            code, message = llm_fallback_audit(reason)
            self._event(session, round_value.round_id, "llm_guidance_fallback", "session", session.session_id, "system", code, message)
            if not proposal_generated:
                self._record_llm_failure(session)
            return round_value.model_copy(update={"llm_guidance": guidance}), decision, action

    def _set_guidance_fallback(self, round_value, reason):
        rejected = [
            *round_value.llm_guidance.get("rejected_deltas", []),
            *[
                {**item, "reason": reason}
                for item in round_value.llm_guidance.get("accepted_deltas", [])
            ],
        ]
        guidance = {
            **round_value.llm_guidance,
            "candidate_delta": None,
            "accepted_deltas": [],
            "rejected_deltas": rejected,
            "accepted_delta_count": 0,
            "rejected_delta_count": len(rejected),
            "adopted_by_agent": False,
            "not_adopted_reason": reason,
            "fallback_reason": reason,
            "rule_fallback": True,
            "final_decision_source": "rule_fallback",
        }
        updated = round_value.model_copy(update={"llm_guidance": guidance})
        self.rounds.save(updated.round_id, updated)
        return updated

    def _record_llm_failure(self, session):
        current = self._session(session.session_id)
        failures = current.llm_consecutive_failures + 1
        self.sessions.update(current.model_copy(update={
            "llm_consecutive_failures": failures,
            "llm_guidance_disabled": failures >= 2,
        }), current.session_version)

    def _candidate(self, session, round_value, parent_plan, parent_plan_id):
        insights = []
        delta_spec = None
        trial_allocation_specs = []
        minority_delta_spec = None
        parameter_limitation = None
        imbalance_limitation = None
        evidence_run_id = self._candidate_evidence_run_id(session, parent_plan_id)
        if evidence_run_id:
            insights = OptimizationAdvisorService(self.runs, self.artifacts).get_insights(evidence_run_id) or []
        if session.current_best_ref is None:
            action_type, operations, reason = "establish_baseline", [], "首轮执行已确认方案，建立可比较的Baseline。"
        else:
            record = self.runs.get_run(evidence_run_id) if evidence_run_id else None
            allowed = set(session.authorization.permission_envelope.allowed_actions)
            ranking = record.result.ranking if record and record.result else []
            best_row = next((item for item in ranking if item.model_id == record.result.best_model), ranking[0] if ranking else None)
            ranked_models = [item.model_id for item in ranking]
            models_without_last = ranked_models[:-1] if len(ranked_models) > 1 else []
            existing_ordered = [model.id for model in parent_plan.models.included]
            existing = set(existing_ordered)
            addable = [spec.model_id for spec in list_model_specs(parent_plan.task.task_type, available_only=True) if spec.model_id not in existing]
            insight_ids = {item.id for item in insights}
            template = session.goal.optimization_template
            resource_risk = "deployment_flash_limit_filtered" in insight_ids or template == "deployment"
            stability_risk = "stability_cv_std_high" in insight_ids or (template == "stability" and session.current_best_ref.cv_std is not None and session.current_best_ref.cv_std > self.MAX_CV_STD_WORSENING)
            top_models_close = "model_top1_top3_close" in insight_ids
            clear_low_value = template != "minority" and len(ranking) > 1 and abs(ranking[0].score - ranking[-1].score) >= self.CLEAR_MODEL_GAP
            resource_safe_models = [model_id for model_id in ranked_models if model_id in existing]
            best_plan_model = next((item for item in parent_plan.models.included if best_row and item.id == best_row.model_id), None)
            if best_row and not get_parameter_protocol(best_row.model_id).supported:
                parameter_limitation = "该模型暂无可自动调整的参数，Agent 将尝试其他合法优化动作。"
            best_space = (
                best_plan_model.parameter_search_space
                if best_plan_model and best_plan_model.parameter_search_space is not None
                else default_parameter_space(best_row.model_id, parent_plan.task.task_type, parent_plan.trial_budget)
                if best_row else {}
            )
            boundary = boundary_expansion(best_row.model_id, best_space, best_row.best_params) if best_row else None
            reduce_complexity = complexity_adjustment(best_row.model_id, best_space, True) if best_row else None
            increase_complexity = complexity_adjustment(best_row.model_id, best_space, False) if best_row else None
            narrow_space = narrow_around_best(best_row.model_id, best_space, best_row.best_params) if best_row else None
            best_artifact = None
            if best_row:
                try: best_artifact = self.artifacts.get_model_artifact(record.run_id, best_row.model_id)
                except Exception: best_artifact = None
            minority_metrics = classification_objective_metrics(best_artifact)
            minority_recall = objective_value(minority_metrics, "minority_recall")
            minority_low = template == "minority" and (minority_recall is None or minority_recall < 0.70)
            remaining_trials = max(0, session.authorization.budget_grant.max_total_trials - session.budget_consumption.trials_used)
            allocations = self._allocate_model_trials(parent_plan, record, remaining_trials, resource_risk, template)
            if minority_low and minority_recall is None:
                imbalance_limitation = "证据不足，无法执行少数类专项优化。"
            if minority_low and minority_recall is not None and supports_class_weight(best_row.model_id) and best_plan_model and best_plan_model.class_weight_policy is None and "set_class_weight_policy" in allowed:
                action_type, reason = "set_class_weight_policy", "少数类 Recall 低于 0.70，启用 balanced 类别权重，让训练过程提高少数类样本影响。"
                operations = [{"operation": "set", "field": "class_weight_policy", "model_id": best_row.model_id, "before": None, "value": "balanced"}]
                minority_delta_spec = {"model_id": best_row.model_id, "target_label": minority_metrics.get("minority_class_label"), "before": None, "after": "balanced", "evidence": ["evaluation_artifact", "minority_recall_below_threshold"], "expected": {"minority_recall": "increase", "worst_class_recall": "increase", "primary_metric": "verify_next_oof"}, "tradeoff": {"precision": "may_decrease", "recall": "expected_increase"}, "risk": "类别权重可能提高少数类 Recall，但也可能降低 Precision 或主指标，必须由下一轮 OOF 验证。"}
            elif minority_low and minority_recall is not None and best_plan_model and (best_plan_model.class_weight_policy is not None or not supports_class_weight(best_row.model_id)) and best_plan_model.decision_threshold is None and supports_threshold_tuning(best_row.model_id) and "tune_decision_threshold" in allowed:
                if not supports_class_weight(best_row.model_id):
                    imbalance_limitation = "当前模型不支持类别权重自动调整，改为评估可审计的 OOF 决策阈值动作。"
                threshold = propose_oof_threshold(best_artifact, best_row.model_id)
                if threshold:
                    action_type, reason = "tune_decision_threshold", "类别权重后少数类 Recall 仍偏低，基于上一轮 OOF Precision-Recall 证据调整决策阈值。"
                    operations = [{"operation": "set", "field": "decision_threshold", "model_id": best_row.model_id, "before": threshold["before_threshold"], "value": threshold["after_threshold"], "target_label": threshold["target_class_label"]}]
                    minority_delta_spec = {"model_id": best_row.model_id, "target_label": threshold["target_class_label"], "before": threshold["before_threshold"], "after": threshold["after_threshold"], "evidence": threshold["evidence_refs"], "expected": {"recall_before": threshold["before_recall"], "recall_after": threshold["after_recall"], "primary_metric_change": threshold["primary_metric_change"]}, "tradeoff": {"precision_before": threshold["before_precision"], "precision_after": threshold["after_precision"], "recall_before": threshold["before_recall"], "recall_after": threshold["after_recall"]}, "risk": threshold["risk"]}
                else:
                    imbalance_limitation = "证据不足，无法执行少数类专项优化。"
            elif minority_low and minority_recall is not None and not supports_class_weight(best_row.model_id):
                imbalance_limitation = "当前模型不支持类别权重自动调整。"
            if minority_delta_spec is not None:
                pass
            elif clear_low_value and models_without_last and "remove_low_value_model" in allowed:
                action_type, operations, reason = "remove_low_value_model", [{"operation": "set", "field": "models", "value": models_without_last}], "候选模型表现差距明显，优先淘汰低价值模型，而不是继续扩大其参数范围。"
            elif resource_risk and reduce_complexity and "reduce_model_complexity" in allowed:
                parameter, before, after = reduce_complexity
                action_type, reason = "reduce_model_complexity", "检测到 Flash 资源风险，降低最佳候选的模型复杂度。"
                operations = [{"operation": "set", "field": "model_parameter_space", "model_id": best_row.model_id, "parameter": parameter, "before": before, "value": after}]
                delta_spec = (best_row.model_id, parameter, before, after, ["deployment_flash_limit_filtered"])
            elif stability_risk and reduce_complexity and "reduce_model_complexity" in allowed:
                parameter, before, after = reduce_complexity
                action_type, reason = "reduce_model_complexity", "CV 标准差偏高，降低模型复杂度以控制验证波动。"
                operations = [{"operation": "set", "field": "model_parameter_space", "model_id": best_row.model_id, "parameter": parameter, "before": before, "value": after}]
                delta_spec = (best_row.model_id, parameter, before, after, ["stability_cv_std_high"])
            elif stability_risk and narrow_space and "narrow_model_search_space" in allowed:
                parameter, before, after = narrow_space
                action_type, reason = "narrow_model_search_space", "CV 标准差偏高，围绕上一轮最佳参数收窄搜索范围。"
                operations = [{"operation": "set", "field": "model_parameter_space", "model_id": best_row.model_id, "parameter": parameter, "before": before, "value": after}]
                delta_spec = (best_row.model_id, parameter, before, after, ["stability_cv_std_high"])
            elif boundary and "expand_model_search_space" in allowed:
                parameter, before, after = boundary
                action_type, reason = "expand_model_search_space", "上一轮最优参数位于搜索边界且目标尚未达到，扩大该模型参数范围。"
                operations = [{"operation": "set", "field": "model_parameter_space", "model_id": best_row.model_id, "parameter": parameter, "before": before, "value": after}]
                delta_spec = (best_row.model_id, parameter, before, after, ["best_parameter_at_boundary"])
            elif resource_risk and resource_safe_models and set(resource_safe_models) != existing and "remove_low_value_model" in allowed:
                action_type, operations, reason = "remove_low_value_model", [{"operation": "set", "field": "models", "value": resource_safe_models}], "检测到 Flash 资源风险，移除未进入有效排名的超限候选。"
            elif top_models_close and boundary and "expand_model_search_space" in allowed:
                parameter, before, after = boundary
                action_type, reason = "expand_model_search_space", "领先模型表现接近，优先扩大 Top 模型的边界参数范围。"
                operations = [{"operation": "set", "field": "model_parameter_space", "model_id": best_row.model_id, "parameter": parameter, "before": before, "value": after}]
                delta_spec = (best_row.model_id, parameter, before, after, ["model_top1_top3_close", "best_parameter_at_boundary"])
            elif top_models_close and parent_plan.trial_budget == "quick" and "expand_search_space" in allowed:
                action_type, operations, reason = "expand_search_space", [{"operation": "set", "field": "trial_budget", "value": "standard"}], "领先模型分数接近，将搜索预算档位从快速提升为标准以增加验证深度。"
            elif len(existing_ordered) > 1 and allocations and "allocate_model_trials" in allowed:
                action_type = "allocate_model_trials"
                operations = [{"operation": "set", "field": "model_trial_quotas", "value": {item["model_id"]: item["after_trials"] for item in allocations}}]
                reason = "根据上一轮排名、指标差距、CV 稳定性、参数空间和资源风险，在剩余授权预算内重新分配模型 Trial。"
                trial_allocation_specs = allocations
            elif len(existing) < 3 and addable and "expand_model_candidates" in allowed:
                expanded = [*existing_ordered, addable[0]]
                action_type, operations, reason = "expand_model_candidates", [{"operation": "set", "field": "models", "value": expanded}], f"当前候选模型不足，新增{get_model_spec(addable[0], parent_plan.task.task_type).display_name_cn}扩大模型覆盖。"
            elif parent_plan.trial_budget == "quick" and "expand_search_space" in allowed:
                action_type, operations, reason = "expand_search_space", [{"operation": "set", "field": "trial_budget", "value": "standard"}], "当前证据尚不足以淘汰模型，将搜索预算档位从快速提升为标准。"
            elif increase_complexity and "increase_model_complexity" in allowed:
                parameter, before, after = increase_complexity
                action_type, reason = "increase_model_complexity", "主指标保持稳定但尚未达到目标，适度提高最佳模型复杂度继续搜索。"
                operations = [{"operation": "set", "field": "model_parameter_space", "model_id": best_row.model_id, "parameter": parameter, "before": before, "value": after}]
                delta_spec = (best_row.model_id, parameter, before, after, ["primary_metric_stable_below_target"])
            elif models_without_last and "remove_low_value_model" in allowed:
                action_type, operations, reason = "remove_low_value_model", [{"operation": "set", "field": "models", "value": models_without_last}], "当前没有可执行的风险专项动作，淘汰排名最低的模型继续验证候选集中后的表现。"
            else:
                raise AgentServiceError("NO_VALID_ACTION", imbalance_limitation or "已分析当前结果，但授权范围内没有尚未执行的合法优化动作。")
        dedupe = f"{session.session_id}:{action_type}:{operations}"
        existing_dedupes = {item.deduplication_key for item in self.objects.actions.list() if item.status not in {"failed", "cancelled"}}
        if dedupe in existing_dedupes and session.current_best_ref is not None:
            # A rejected candidate leaves Current Best unchanged. Do not repeat
            # the same mutation; try the next evidence-compatible authorized
            # operation so patience can observe a second independent attempt.
            if action_type != "expand_search_space" and parent_plan.trial_budget == "quick" and "expand_search_space" in allowed:
                action_type = "expand_search_space"
                operations = [{"operation": "set", "field": "trial_budget", "value": "standard"}]
                reason = "上一项候选调整未形成有效提升且不能重复执行，改为扩大搜索预算档位继续验证。"
                delta_spec = None
                trial_allocation_specs = []
                minority_delta_spec = None
            elif action_type != "remove_low_value_model" and models_without_last and "remove_low_value_model" in allowed:
                action_type = "remove_low_value_model"
                operations = [{"operation": "set", "field": "models", "value": models_without_last}]
                reason = "上一项候选调整未形成有效提升且不能重复执行，改为淘汰低价值模型继续验证。"
                delta_spec = None
                trial_allocation_specs = []
                minority_delta_spec = None
            dedupe = f"{session.session_id}:{action_type}:{operations}"
        if dedupe in existing_dedupes:
            raise AgentServiceError("DUPLICATE_ACTION", "相同Agent Action已经生成，且没有其他已授权的有效调整可执行。")
        decision = AgentDecision(round_id=round_value.round_id, insight_ids=[item.id for item in insights], decision_type=action_type, reason=reason)
        required_permission = {"expand_search_space": "search_space", "remove_low_value_model": "models", "expand_model_candidates": "models", "expand_model_search_space": "search_space", "narrow_model_search_space": "search_space", "reduce_model_complexity": "model_complexity", "increase_model_complexity": "model_complexity", "allocate_model_trials": "trial_allocation", "set_class_weight_policy": "class_imbalance", "tune_decision_threshold": "class_imbalance", "class_imbalance_strategy_preview": "class_imbalance"}.get(action_type)
        supported_insights = {"model_top1_top3_close", "deployment_flash_limit_filtered", "stability_cv_std_high"}
        unsupported_insights = [item.model_dump(mode="json") for item in insights if item.id not in supported_insights]
        action = AgentAction(decision_id=decision.decision_id, round_id=round_value.round_id, action_type=action_type, trigger={"insight_ids": decision.insight_ids, "reason": reason, "recognized_insights": [item.model_dump(mode="json") for item in insights], "unhandled_insights": unsupported_insights, "parameter_space_limitation": parameter_limitation, "class_imbalance_limitation": imbalance_limitation}, target_fields=[op.get("field") for op in operations], operations=operations, permission_required=[required_permission] if required_permission else [], estimated_cost={"additional_trials": min(30, session.authorization.budget_grant.max_total_trials - session.budget_consumption.trials_used), "expected_runtime_minutes": 20}, expected_effect={"target_metric": self._primary(session).metric, "direction": "increase", "confidence_source": "rule_based_heuristic", "rationale": reason}, risk_level="low", deduplication_key=dedupe)
        permission = self._permission(session, action)
        plan = parent_plan
        for op in operations:
            if op["field"] == "models":
                current = {model.id: model for model in plan.models.included}
                kept = []
                for model_id in op["value"]:
                    model = current.get(model_id)
                    if model is None:
                        spec = get_model_spec(model_id, plan.task.task_type)
                        model = PlanModel(id=model_id, display_name=spec.display_name_cn, reasons=[PlanReason(code="agent_registry_expansion", message="Agent根据统一Model Registry扩展候选模型。")])
                    kept.append(model)
                plan = plan.model_copy(update={"models": plan.models.model_copy(update={"included": kept})})
            elif op["field"] == "trial_budget":
                plan = plan.model_copy(update={"trial_budget": op["value"]})
            elif op["field"] == "model_parameter_space":
                changed = []
                for model in plan.models.included:
                    if model.id != op["model_id"]:
                        changed.append(model)
                        continue
                    current_space = model.parameter_search_space or default_parameter_space(model.id, plan.task.task_type, plan.trial_budget)
                    updated_space = {**current_space, op["parameter"]: list(op["value"])}
                    changed.append(model.model_copy(update={"parameter_search_space": updated_space}))
                plan = plan.model_copy(update={"models": plan.models.model_copy(update={"included": changed})})
            elif op["field"] == "model_trial_quotas":
                quotas = op["value"]
                changed = [model.model_copy(update={"trial_quota": quotas.get(model.id, 0)}) for model in plan.models.included]
                plan = plan.model_copy(update={"models": plan.models.model_copy(update={"included": changed})})
            elif op["field"] == "class_weight_policy":
                changed = [model.model_copy(update={"class_weight_policy": op["value"]}) if model.id == op["model_id"] else model for model in plan.models.included]
                plan = plan.model_copy(update={"models": plan.models.model_copy(update={"included": changed})})
            elif op["field"] == "decision_threshold":
                changed = [model.model_copy(update={"decision_threshold": op["value"], "threshold_target_label": op["target_label"]}) if model.id == op["model_id"] else model for model in plan.models.included]
                plan = plan.model_copy(update={"models": plan.models.model_copy(update={"included": changed})})
        constraint = validate_plan_constraints(plan, self._constraints(session, parent_plan))
        if not permission["allowed"]: raise AgentServiceError("AUTHORIZATION_REQUIRED", "Action超出授权范围。")
        if not constraint.valid: raise AgentServiceError("CONSTRAINT_FAILED", "Candidate Plan未通过Constraint Validator。")
        action = action.model_copy(update={"status": "validated", "permission_result": permission})
        plan_deltas = []
        if delta_spec:
            model_id, parameter, before, after, evidence = delta_spec
            before_model = next(item for item in parent_plan.models.included if item.id == model_id)
            after_model = next(item for item in plan.models.included if item.id == model_id)
            before_space = before_model.parameter_search_space or default_parameter_space(model_id, plan.task.task_type, parent_plan.trial_budget)
            after_space = after_model.parameter_search_space or default_parameter_space(model_id, plan.task.task_type, plan.trial_budget)
            increment = grid_size(after_space) - grid_size(before_space)
            plan_deltas.append(PlanDelta(
                operation_type=action_type, target_model_id=model_id, target_parameter=parameter,
                before_values=before, after_values=after, reason=reason, evidence_sources=evidence,
                estimated_trial_increment=increment, authorization_result="allowed" if permission["allowed"] else "denied",
                validator_result="passed" if constraint.valid else "failed",
            ))
        if trial_allocation_specs:
            expected_total = sum(item["after_trials"] for item in trial_allocation_specs)
            remaining_budget = max(0, session.authorization.budget_grant.max_total_trials - session.budget_consumption.trials_used)
            for item in trial_allocation_specs:
                allocated_model = next(model for model in plan.models.included if model.id == item["model_id"])
                available_combinations = len(iter_param_grid(
                    allocated_model.id, plan.task.task_type, plan.trial_budget,
                    allocated_model.parameter_search_space,
                ))
                plan_deltas.append(TrialAllocationDelta(
                    target_model_id=item["model_id"], before_trials=item["before_trials"],
                    after_trials=item["after_trials"], reason=item["reason"], evidence_refs=item["evidence_refs"],
                    previous_rank=item["previous_rank"], previous_score=item["previous_score"], cv_std=item["cv_std"],
                    expected_total_trials=expected_total, remaining_budget=remaining_budget,
                    available_parameter_combinations=available_combinations,
                    expected_actual_trials=min(item["after_trials"], available_combinations),
                    quota_limited_by_grid=available_combinations < item["after_trials"],
                    authorization_result="allowed" if permission["allowed"] else "denied",
                    validator_result="passed" if constraint.valid else "failed",
                ))
        if minority_delta_spec:
            plan_deltas.append(MinorityOptimizationDelta(
                operation_type=action_type, target_model_id=minority_delta_spec["model_id"],
                target_class_label=str(minority_delta_spec["target_label"]),
                before=minority_delta_spec["before"], after=minority_delta_spec["after"], reason=reason,
                evidence_refs=minority_delta_spec["evidence"], expected_effect=minority_delta_spec["expected"],
                precision_recall_tradeoff=minority_delta_spec["tradeoff"], risk_notice=minority_delta_spec["risk"],
                authorization_result="allowed" if permission["allowed"] else "denied",
                validator_result="passed" if constraint.valid else "failed",
            ))
        candidate = CandidatePlan(round_id=round_value.round_id, parent_plan_id=parent_plan_id, action_ids=[action.action_id], plan=plan, permission_report=permission, constraint_report=constraint.model_dump(mode="json"), plan_deltas=plan_deltas)
        action = action.model_copy(update={"status": "materialized", "candidate_plan_id": candidate.candidate_plan_id})
        return decision, action, candidate

    def _compile(self, candidate):
        validation = validate_plan(candidate.plan)
        if not validation.summary.can_compile: raise AgentServiceError("PLAN_VALIDATION_FAILED", "Candidate Plan无法编译。")
        compiled = compile_plan(candidate.plan, validation)
        return ExecutablePlan(candidate_plan_id=candidate.candidate_plan_id, plan=candidate.plan, compile_feedback=compiled.feedback.model_dump(mode="json"), config_preview=compiled.config.model_dump(mode="json"))

    def _permission(self, session, action):
        envelope = session.authorization.permission_envelope
        if action.action_type in envelope.prohibited_actions: return {"allowed": False, "result": "prohibited"}
        if action.action_type in envelope.reauthorization_actions: return {"allowed": False, "result": "authorization_required"}
        return {"allowed": action.action_type in envelope.allowed_actions, "result": "allowed" if action.action_type in envelope.allowed_actions else "denied", "authorization_id": session.authorization.authorization_id}

    def _allocate_model_trials(self, plan, record, remaining_trials, resource_risk=False, template="performance"):
        """Deterministic V1 scheduler. Quotas are authorization caps, not promised grid size."""
        if remaining_trials <= 0 or not record or not record.result:
            return []
        ranking = list(record.result.ranking)
        rank_by_id = {row.model_id: row for row in ranking}
        metrics = record.result.metrics
        close_top = len(ranking) > 1 and abs(ranking[0].score - ranking[1].score) < self.CLEAR_MODEL_GAP
        weights = {}
        evidence = {}
        reasons = {}
        minority_values = {}
        if template == "minority":
            for model in plan.models.included:
                try:
                    artifact = self.artifacts.get_model_artifact(record.run_id, model.id)
                except Exception:
                    artifact = None
                minority_values[model.id] = objective_value(classification_objective_metrics(artifact), "minority_recall")
        best_minority = max((value for value in minority_values.values() if value is not None), default=None)
        for model in plan.models.included:
            row = rank_by_id.get(model.id)
            detail = metrics.get(model.id, {}) if isinstance(metrics, dict) else {}
            previous_trials = len(detail.get("trials", [])) if isinstance(detail, dict) else 0
            if row is None:
                weights[model.id] = 0
                evidence[model.id] = ["model_failed_or_filtered"]
                reasons[model.id] = "上一轮失败、不可执行或未进入有效排名，本轮不分配 Trial。"
                continue
            weight = 4 if row.rank == 1 else 2 if row.rank == 2 else 1
            refs = [f"previous_rank:{row.rank}", f"previous_score:{row.score:.8f}"]
            if close_top and row.rank <= 3:
                weight = 3
                refs.append("top_models_close")
            fold_scores = detail.get("best_fold_scores", []) if isinstance(detail, dict) else []
            cv_std = pstdev(fold_scores) if len(fold_scores) > 1 else 0.0
            if cv_std > self.MAX_CV_STD_WORSENING:
                weight = min(weight, 2)
                refs.append("cv_stability_risk")
            if model.parameter_search_space is not None:
                weight += 2
                refs.append("parameter_space_expanded_or_adjusted")
            if template == "minority" and minority_values.get(model.id) is not None:
                if minority_values[model.id] == best_minority:
                    weight += 2
                    refs.append("best_minority_recall")
                    reasons[model.id] = "少数类 Recall 表现领先，保留更多 Trial 继续验证。"
                elif best_minority is not None and best_minority - minority_values[model.id] >= 0.05:
                    weight = min(weight, 1)
                    refs.append("minority_recall_trailing")
            if resource_risk and row.rank == 1:
                weight = min(weight, 2)
                refs.append("flash_or_model_size_risk")
            if len(ranking) > 1 and abs(ranking[0].score - row.score) >= self.CLEAR_MODEL_GAP and row.rank > 1:
                weight = min(weight, 1)
                refs.append("clearly_trailing")
            weights[model.id] = weight
            evidence[model.id] = refs
            if model.id in reasons:
                pass
            elif row.rank == 1:
                reasons[model.id] = "上一轮排名第 1 且尚未达到目标，继续投入更多 Trial 深入搜索。"
            elif close_top and row.rank <= 3:
                reasons[model.id] = "与领先模型表现接近，采用相对均衡的 Trial 配额继续比较。"
            else:
                reasons[model.id] = "上一轮相对落后，减少 Trial，仅保留必要验证预算。"
            evidence[model.id].append(f"previous_trials:{previous_trials}")
        positive = [model.id for model in plan.models.included if weights.get(model.id, 0) > 0]
        if not positive:
            return []
        target_total = min(30, remaining_trials)
        total_weight = sum(weights[item] for item in positive)
        quotas = {item: (target_total * weights[item]) // total_weight for item in positive}
        for item in positive:
            if quotas[item] == 0 and sum(quotas.values()) < target_total:
                quotas[item] = 1
        order = sorted(positive, key=lambda item: (-weights[item], next(i for i, m in enumerate(plan.models.included) if m.id == item)))
        cursor = 0
        while sum(quotas.values()) < target_total:
            quotas[order[cursor % len(order)]] += 1
            cursor += 1
        output = []
        for model in plan.models.included:
            row = rank_by_id.get(model.id)
            detail = metrics.get(model.id, {}) if isinstance(metrics, dict) else {}
            folds = detail.get("best_fold_scores", []) if isinstance(detail, dict) else []
            before = model.trial_quota if model.trial_quota is not None else len(detail.get("trials", [])) if isinstance(detail, dict) else 0
            output.append({
                "model_id": model.id, "before_trials": before, "after_trials": quotas.get(model.id, 0),
                "reason": reasons[model.id], "evidence_refs": evidence[model.id],
                "previous_rank": row.rank if row else None, "previous_score": row.score if row else None,
                "cv_std": pstdev(folds) if len(folds) > 1 else None,
            })
        return output

    def _parent_plan(self, session):
        exploration = self._minority_exploration_round(session)
        if exploration and exploration.executable_plan_id:
            executable = self.objects.executable_plans.get(exploration.executable_plan_id)
            if executable is not None:
                return executable.plan, executable.executable_plan_id
        if session.current_best_ref:
            executable = self.objects.executable_plans.get(session.current_best_ref.plan_id)
            if executable is not None:
                return executable.plan, executable.executable_plan_id
        return self._confirmed_plan(session).experiment_plan, session.confirmed_plan_id

    def _minority_exploration_round(self, session):
        """Keep a validated minority-optimization chain even before promotion.

        A class-weight candidate can improve minority recall without replacing the
        performance best. Threshold tuning must build on that executed candidate
        and its OOF artifact, while promotion still compares against Current Best.
        """
        if session.goal.optimization_template != "minority":
            return None
        for round_value in reversed(self.rounds.list_session(session.session_id)):
            if round_value.status != "completed" or not round_value.run_id or not round_value.executable_plan_id:
                continue
            executable = self.objects.executable_plans.get(round_value.executable_plan_id)
            if executable is None:
                continue
            if any(
                model.class_weight_policy is not None and model.decision_threshold is None
                for model in executable.plan.models.included
            ):
                return round_value
        return None

    def _candidate_evidence_run_id(self, session, parent_plan_id):
        exploration = self._minority_exploration_round(session)
        if exploration and exploration.executable_plan_id == parent_plan_id:
            return exploration.run_id
        return session.current_best_ref.run_id if session.current_best_ref else None

    def _constraints(self, session, plan):
        fields = {
            "metric": ResolvedFieldConstraint(field="metric", source="user", locked=True, value=plan.metric.primary),
            "validation": ResolvedFieldConstraint(field="validation", source="user", locked=True, value=plan.validation.strategy),
            "model_selection": ResolvedFieldConstraint(field="model_selection", source="planner", locked=False),
            "search_budget": ResolvedFieldConstraint(field="search_budget", source="planner", locked=False),
        }
        return ResolvedExperimentConstraints(mode="hybrid", fields=fields)

    def _reference(self, session, round_value, executable, record):
        result = record.result; best = next(item for item in result.ranking if item.model_id == result.best_model)
        scores = result.metrics.get(result.best_model, {}).get("best_fold_scores", [])
        std = pstdev(scores) if len(scores) > 1 else None
        try: artifact = self.artifacts.get_model_artifact(record.run_id, result.best_model)
        except Exception: artifact = None
        objective_metrics = classification_objective_metrics(artifact)
        required = self._required_satisfied(session, artifact, best.score, objective_metrics)
        deployment = result.metrics.get("_deployment_constraints", {}) if isinstance(result.metrics, dict) else {}
        flash_evaluations = deployment.get("flash_evaluations", {}) if isinstance(deployment, dict) else {}
        flash = flash_evaluations.get(result.best_model, {}) if isinstance(flash_evaluations, dict) else {}
        resource_metrics = {
            "flash_kb": flash.get("actual_flash_kb") if isinstance(flash, dict) else None,
            "flash_satisfied": flash.get("satisfied") if isinstance(flash, dict) else None,
            "flash_constraint_enabled": bool(deployment.get("flash_limit_enabled")) if isinstance(deployment, dict) else False,
        }
        return CandidateReference(session_id=session.session_id, round_id=round_value.round_id, dataset_ref=session.goal.dataset_ref, plan_id=executable.executable_plan_id, run_id=record.run_id, model_id=result.best_model, artifact_id=f"{record.run_id}:{result.best_model}" if artifact else None, metric=best.metric, metric_direction="minimize" if best.metric.lower() in {"rmse", "mae", "mse"} else "maximize", validation=executable.plan.validation.strategy, primary_score=best.score, cv_std=std, resource_metrics=resource_metrics, required_objectives_satisfied=required, risk_codes=[item.code for item in artifact.warnings] if artifact else [], objective_metrics=objective_metrics)

    def _compare(self, session, candidate):
        current = session.current_best_ref
        if current is None:
            guardrails = self._guardrails(session, None, candidate, True, None, None)
            return ComparisonResult(comparable=True, required_objectives_satisfied=candidate.required_objectives_satisfied, primary_delta=None, promotion_decision="promote", reasons=["首轮候选建立 Baseline 和 Current Best。"], guardrails=guardrails, template=session.goal.optimization_template)
        comparable = current.dataset_ref == candidate.dataset_ref and current.metric == candidate.metric and current.validation == candidate.validation
        delta = candidate.primary_score - current.primary_score if candidate.metric_direction == "maximize" else current.primary_score - candidate.primary_score
        cv_delta = (candidate.cv_std - current.cv_std) if candidate.cv_std is not None and current.cv_std is not None else None
        guardrails = self._guardrails(session, current, candidate, comparable, delta, cv_delta)
        blocking = [item for item in guardrails if item.required and item.status != "satisfied"]
        stability_ok = not any(item.guardrail_id == "cv_stability" for item in blocking)
        flash_ok = not any(item.guardrail_id == "flash_size" for item in blocking)
        evidence_ok = not any(item.guardrail_id == "evaluation_artifact" for item in blocking)
        reasons = []
        if not comparable: reasons.append("与当前最佳不可直接比较。")
        if not evidence_ok: reasons.append("Evaluation Artifact 证据不足，无法确认优于当前最佳。")
        required = [item for item in session.goal.objectives if item.priority == "required"]
        # Older clients represented the primary target as a same-metric
        # `required` objective. Missing that aspirational target must not prevent
        # an improved candidate from becoming the parent of the next round.
        hard_required_ok = candidate.required_objectives_satisfied or all(item.metric == self._primary(session).metric for item in required)
        if not candidate.required_objectives_satisfied:
            reasons.append("用户设定的性能目标尚未达到；如主指标已有有效提升，仍可晋升为当前最佳并继续优化。" if hard_required_ok else "用户要求的硬性目标约束尚未满足。")
        if not stability_ok: reasons.append("CV 稳定性明显恶化，拒绝仅凭主指标提升晋升。")
        if not flash_ok: reasons.append("模型大小不满足已授权的 Flash 硬约束。")
        if comparable and delta < session.goal.minimum_primary_delta: reasons.append("主指标提升不足。")
        primary_improved = delta >= session.goal.minimum_primary_delta
        tolerance_band = abs(delta) <= self._primary(session).tolerance
        deployment_friendly = session.goal.optimization_template == "deployment" and tolerance_band and self._deployment_better(current, candidate)
        current_minority = objective_value(current.objective_metrics, "minority_recall")
        candidate_minority = objective_value(candidate.objective_metrics, "minority_recall")
        minority_friendly = session.goal.optimization_template == "minority" and current_minority is not None and candidate_minority is not None and candidate_minority - current_minority >= 0.05 and delta >= -self._primary(session).tolerance
        promote = comparable and evidence_ok and hard_required_ok and not blocking and (primary_improved or deployment_friendly or minority_friendly)
        if promote: reasons.append("主指标达到最小提升阈值，且稳定性、资源约束与评估证据均通过。")
        if deployment_friendly and promote: reasons.append("主指标位于容差带内，候选模型更小或更稳定；按部署优先模板晋升，并保留其部署友好身份，不宣称为性能最佳。")
        if minority_friendly and promote: reasons.append("少数类 Recall 明显提升且主指标未明显恶化，按少数类优先模板保留为少数类友好候选。")
        for item in blocking: reasons.append(item.reason)
        return ComparisonResult(comparable=comparable, required_objectives_satisfied=candidate.required_objectives_satisfied, primary_delta=delta if comparable else None, cv_std_delta=cv_delta, resource_constraints_satisfied=flash_ok, promotion_decision="promote" if promote else "keep_current", reasons=reasons, guardrails=guardrails, template=session.goal.optimization_template, deployment_friendly=deployment_friendly)

    def _guardrails(self, session, current, candidate, comparable, delta, cv_delta):
        template = session.goal.optimization_template
        results = [GuardrailResult(
            guardrail_id="comparability", label="与当前最佳可比",
            status="satisfied" if comparable else "violated", required=True,
            reason="候选与当前最佳的数据、指标和验证策略一致。" if comparable else "候选与当前最佳不可直接比较。",
        )]
        results.append(GuardrailResult(
            guardrail_id="evaluation_artifact", label="Evaluation Artifact",
            status="satisfied" if candidate.artifact_id else "evidence_missing", required=True,
            reason="Evaluation Artifact 可用于多目标判断。" if candidate.artifact_id else "证据不足，无法确认该约束是否满足。",
        ))
        primary = self._primary(session)
        if primary.target_value is not None:
            primary_ok = threshold_satisfied(candidate.primary_score, primary.operator, primary.target_value, primary.tolerance)
            primary_status = "satisfied" if primary_ok else "violated"
            primary_reason = f"主指标为 {candidate.primary_score:.4f}，目标为 {primary.operator} {primary.target_value:.4f}。"
        elif delta is None or delta >= session.goal.minimum_primary_delta:
            primary_status, primary_reason = "satisfied", "主指标证据可用，且满足当前轮最低提升判断。"
        else:
            primary_status, primary_reason = "violated", "主指标提升未达到最小有效提升阈值。"
        results.append(GuardrailResult(guardrail_id="primary_objective", label="主目标", status=primary_status, actual_value=candidate.primary_score, threshold=primary.target_value, reason=primary_reason, required=False))
        minority_required = template == "minority" or any(item.priority == "required" and item.metric in {"minority_recall", "worst_class_recall", "positive_class_recall"} for item in session.goal.objectives)
        if minority_required:
            for metric, label, label_key in [
                ("minority_recall", "少数类 Recall", "minority_class_label"),
                ("worst_class_recall", "最差类别 Recall", "worst_class_label"),
            ]:
                value = objective_value(candidate.objective_metrics, metric)
                previous = objective_value(current.objective_metrics, metric) if current else None
                objective = next((item for item in session.goal.objectives if item.metric == metric and item.priority == "required"), None)
                threshold = objective.target_value if objective else (previous - 0.02 if previous is not None else None)
                if candidate.objective_metrics.get("evidence_status") == "unsupported":
                    status, reason = "unsupported", "当前任务不支持该少数类指标，不能视为已满足。"
                elif value is None or threshold is None:
                    status, reason = "evidence_missing", "证据不足，无法确认该约束是否满足。"
                else:
                    ok = threshold_satisfied(value, objective.operator if objective else ">=", threshold, objective.tolerance if objective else 0.0)
                    status = "satisfied" if ok else "violated"
                    reason = f"{label} 为 {value:.4f}，约束下限为 {threshold:.4f}。" if ok else f"{label} 从 {previous:.4f} 降至 {value:.4f}，违反少数类优先目标，因此不自动晋升。"
                results.append(GuardrailResult(
                    guardrail_id=metric, label=label, status=status, actual_value=value,
                    threshold=threshold, class_label=candidate.objective_metrics.get(label_key), reason=reason, required=True,
                ))
        stability_required = template == "stability" or any(item.field == "cv_std_worsening" and item.hard for item in session.goal.constraints)
        if stability_required:
            if candidate.cv_std is None or (current is not None and current.cv_std is None):
                status, reason = "evidence_missing", "证据不足，无法确认 CV 稳定性约束是否满足。"
            elif current is None or cv_delta is None or cv_delta <= self.MAX_CV_STD_WORSENING:
                status, reason = "satisfied", "CV 标准差未明显恶化。"
            else:
                status, reason = "violated", "CV 标准差明显恶化，稳定性优先目标阻止自动晋升。"
            results.append(GuardrailResult(guardrail_id="cv_stability", label="CV 稳定性", status=status, actual_value=candidate.cv_std, threshold=self.MAX_CV_STD_WORSENING, reason=reason, required=True))
        flash_required = template == "deployment" or any(item.field == "flash_constraint" and item.hard for item in session.goal.constraints)
        if flash_required:
            state = candidate.resource_metrics.get("flash_satisfied")
            if state is True:
                status, reason = "satisfied", "模型 Flash 实测值满足已确认限制。"
            elif state is False:
                status, reason = "violated", "模型大小超过已确认的 Flash 限制。"
            elif candidate.resource_metrics.get("flash_constraint_enabled"):
                status, reason = "evidence_missing", "证据不足，无法确认 Flash 约束是否满足。"
            else:
                status, reason = "unsupported", "未设置 Flash 限制，不能把资源约束视为已满足。"
            results.append(GuardrailResult(guardrail_id="flash_size", label="Flash / 模型大小", status=status, actual_value=candidate.resource_metrics.get("flash_kb"), reason=reason, required=True))
        return results

    @staticmethod
    def _deployment_better(current, candidate):
        current_flash, candidate_flash = current.resource_metrics.get("flash_kb"), candidate.resource_metrics.get("flash_kb")
        if current_flash is not None and candidate_flash is not None and candidate_flash < current_flash:
            return True
        return current.cv_std is not None and candidate.cv_std is not None and candidate.cv_std < current.cv_std

    def _stop(self, session):
        auth = session.authorization; budget = auth.budget_grant; used = session.budget_consumption
        if auth.status != "active": return StopResolution(primary_reason="authorization_revoked", terminal=True)
        if session.current_best_ref and session.current_best_ref.required_objectives_satisfied and self._primary_target_met(session, session.current_best_ref): return StopResolution(primary_reason="goal_achieved", terminal=True, evidence=[session.current_best_ref.reference_id])
        # Trial/time exhaustion always closes the gate before another Run.
        if used.trials_used >= budget.max_total_trials or used.runtime_minutes >= budget.max_runtime_minutes: return StopResolution(primary_reason="budget_exhausted", terminal=True, evidence=[f"rounds={used.rounds_used}", f"trials={used.trials_used}", f"runtime_minutes={used.runtime_minutes:.6f}"])
        if used.consecutive_failures >= budget.max_consecutive_failures: return StopResolution(primary_reason="consecutive_failures", terminal=True)
        patience = next((item.patience_rounds for item in auth.stop_policy.conditions if item.reason == "no_meaningful_improvement"), 2) or 2
        compared_rounds = [item for item in self.rounds.list_session(session.session_id) if item.comparison_result and item.comparison_result.primary_delta is not None]
        if len(compared_rounds) >= patience:
            recent = compared_rounds[-patience:]
            if all((item.comparison_result.primary_delta or 0) < session.goal.minimum_primary_delta for item in recent):
                return StopResolution(primary_reason="no_meaningful_improvement", terminal=True, evidence=[item.round_id for item in recent])
        if used.rounds_used >= budget.max_rounds: return StopResolution(primary_reason="budget_exhausted", terminal=True, evidence=[f"rounds={used.rounds_used}", f"trials={used.trials_used}", "limit=max_rounds"])
        return None

    def _required_satisfied(self, session, artifact, primary_score, objective_metrics=None):
        metrics = dict(artifact.scalar_metrics) if artifact else {}
        metrics.update(objective_metrics or {})
        metrics.setdefault(self._primary(session).metric, primary_score)
        for obj in session.goal.objectives:
            if obj.priority != "required": continue
            value = metrics.get(obj.metric)
            if value is None or not threshold_satisfied(value, obj.operator, obj.target_value, obj.tolerance): return False
        return True

    def _pareto_summary(self, session, rounds):
        refs = [item.candidate_ref for item in rounds if item.candidate_ref is not None]
        categories = []
        def missing(category, label):
            return ParetoCandidateSummary(category=category, label=label, status="evidence_missing", reason="证据不足，暂无法给出该候选。")
        if refs:
            reverse = self._primary(session).operator not in {"minimize", "<="}
            performance = sorted(refs, key=lambda ref: ref.primary_score, reverse=reverse)[0]
            categories.append(ParetoCandidateSummary(category="performance", label="性能最佳候选", status="available", round_id=performance.round_id, run_id=performance.run_id, model_id=performance.model_id, value=performance.primary_score, reason="按已锁定主指标确定性排序。"))
        else: categories.append(missing("performance", "性能最佳候选"))
        stable = [ref for ref in refs if ref.cv_std is not None]
        if stable:
            item = min(stable, key=lambda ref: ref.cv_std)
            categories.append(ParetoCandidateSummary(category="stability", label="稳定性最佳候选", status="available", round_id=item.round_id, run_id=item.run_id, model_id=item.model_id, value=item.cv_std, reason="CV 标准差最低。"))
        else: categories.append(missing("stability", "稳定性最佳候选"))
        deployable = [ref for ref in refs if ref.resource_metrics.get("flash_kb") is not None]
        if deployable:
            item = min(deployable, key=lambda ref: ref.resource_metrics["flash_kb"])
            categories.append(ParetoCandidateSummary(category="deployment", label="部署友好候选", status="available", round_id=item.round_id, run_id=item.run_id, model_id=item.model_id, value=item.resource_metrics["flash_kb"], reason="基于主机生成的序列化模型 Flash 体积；不代表设备延迟或 RAM 实测。"))
        else: categories.append(missing("deployment", "部署友好候选"))
        minority = [ref for ref in refs if objective_value(ref.objective_metrics, "minority_recall") is not None]
        if minority:
            item = max(minority, key=lambda ref: objective_value(ref.objective_metrics, "minority_recall"))
            categories.append(ParetoCandidateSummary(category="minority", label="少数类表现最佳候选", status="available", round_id=item.round_id, run_id=item.run_id, model_id=item.model_id, value=objective_value(item.objective_metrics, "minority_recall"), reason=f"少数类 {item.objective_metrics.get('minority_class_label')} Recall 最高。"))
        else: categories.append(missing("minority", "少数类表现最佳候选"))
        return categories

    def _primary_target_met(self, session, ref):
        obj = self._primary(session)
        required = [item for item in session.goal.objectives if item.priority == "required"]
        if required: return ref.required_objectives_satisfied
        if obj.operator == "maximize" or obj.operator == "minimize": return False
        return ref.primary_score >= obj.target_value - obj.tolerance if obj.operator == ">=" else ref.primary_score <= obj.target_value + obj.tolerance

    @staticmethod
    def _primary(session): return next(item for item in session.goal.objectives if item.priority == "primary")
    @staticmethod
    def _baseline(candidate): return BaselineReference(**{**candidate.model_dump(exclude={"reference_id", "reference_type"}), "reference_type": "baseline"})
    @staticmethod
    def _trial_count(record): return sum(len(details.get("trials", [])) for key, details in record.result.metrics.items() if not key.startswith("_") and isinstance(details, dict)) or len(record.result.ranking)
    @staticmethod
    def _estimated_trials(executable):
        plan = executable.plan
        return sum(
            min(
                len(iter_param_grid(model.id, plan.task.task_type, plan.trial_budget, model.parameter_search_space)),
                model.trial_quota if model.trial_quota is not None else 10**9,
            )
            for model in plan.models.included
            if any(item.get("id") == model.id for item in executable.compile_feedback.get("executed_models", []))
        )
    @staticmethod
    def _validation_fold_count(executable):
        plan = executable.plan
        if plan.validation.strategy != "leave_one_group_out":
            return plan.validation.folds or 5
        if not plan.validation.group_column or not plan.source_path:
            return 0
        try:
            from app.dataset.loader import load_dataset
            groups = load_dataset(Path(plan.source_path))[plan.validation.group_column]
            return int(groups.nunique(dropna=False))
        except (OSError, ValueError, KeyError):
            return 0
    def _stop_before_run_for_budget(self, session, round_value, required_trials, remaining_trials):
        for action_id in round_value.action_ids:
            action_value = self.objects.actions.get(action_id)
            if action_value:
                self.objects.actions.save(action_id, action_value.model_copy(update={"status": "cancelled"}))
        stopped_round = round_value.model_copy(update={
            "status": "cancelled",
            "end_reason": "budget_exhausted_before_run",
            "ended_at": now(),
        })
        self.rounds.save(round_value.round_id, stopped_round)
        stop = StopResolution(
            primary_reason="budget_exhausted",
            terminal=True,
            evidence=[
                f"trials_used={session.budget_consumption.trials_used}",
                f"remaining_trials={remaining_trials}",
                f"required_trials={required_trials}",
            ],
        )
        updated = self.sessions.update(session.model_copy(update={
            "status": "completed",
            "current_round_id": round_value.round_id,
            "round_ids": [*session.round_ids, round_value.round_id],
            "stop_resolution": stop,
            "ended_at": now(),
        }), session.session_version)
        self._event(
            updated,
            round_value.round_id,
            "session_stopped",
            "session",
            session.session_id,
            "system",
            "BUDGET_EXHAUSTED_BEFORE_RUN",
            f"Round requires {required_trials} trials but only {remaining_trials} authorized trials remain; no Run was created.",
            stop.evidence,
        )
        return self.detail(session.session_id)
    def _confirmed_plan(self, session):
        record = self.plans.get_latest_record(session.confirmed_plan_id); confirmed = record.to_confirmed_plan()
        if confirmed is None: raise AgentServiceError("CONFIRMED_PLAN_MISSING", "已确认方案不可用。")
        return confirmed
    def _session(self, session_id):
        value = self.sessions.get(session_id)
        if value is None: raise AgentServiceError("SESSION_NOT_FOUND", "Agent Session不存在。", 404)
        return value
    def _round_failed(self, session, round_value, reason):
        for action_id in round_value.action_ids:
            action_value = self.objects.actions.get(action_id)
            if action_value: self.objects.actions.save(action_id, action_value.model_copy(update={"status": "failed"}))
        self.rounds.save(round_value.round_id, round_value.model_copy(update={"status": "failed", "end_reason": reason, "ended_at": now()}))
        current = self._session(session.session_id); consumption = current.budget_consumption.model_copy(update={"rounds_used": current.budget_consumption.rounds_used + 1, "consecutive_failures": current.budget_consumption.consecutive_failures + 1})
        self.sessions.update(current.model_copy(update={"round_ids": [*current.round_ids, round_value.round_id], "current_round_id": round_value.round_id, "budget_consumption": consumption}), current.session_version)
        return self.detail(session.session_id)
    def _event(self, session, round_id, event_type, entity_type, entity_id, actor, code, reason, evidence=None):
        self.lineage.append(LineageEvent(session_id=session.session_id, round_id=round_id, event_type=event_type, entity_type=entity_type, entity_id=entity_id, actor_type=actor, reason_code=code, reason=reason, evidence_refs=evidence or []))


default_agent_service = AgentService()
