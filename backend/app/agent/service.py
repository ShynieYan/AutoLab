from datetime import datetime, timezone
from pathlib import Path
from statistics import pstdev
from typing import Optional

from app.agent.schemas import (
    AgentAction, AgentAuthorization, AgentDecision, AgentDryRunResponse, AgentRound,
    AgentSession, AgentSessionCreateRequest, AgentSessionDetail, BaselineReference,
    CandidatePlan, CandidateReference, ComparisonResult, ExecutablePlan, LineageEvent,
    PermissionEnvelope, StopResolution, VersionRef,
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
from app.results.context_store import default_results_context_store
from app.run.schemas import RunStatus
from app.run.service import start_run
from app.run.store import PersistentRunStore, default_run_store
from app.setup.confirmation import ConfirmedPlanStore, confirmed_plan_store
from app.setup.dataset_context import load_dataset_summary


def now(): return datetime.now(timezone.utc)


class AgentServiceError(ValueError):
    def __init__(self, code: str, message: str, status_code: int = 409):
        super().__init__(message); self.code = code; self.status_code = status_code


class AgentService:
    def __init__(self, sessions: AgentSessionStore = default_session_store, rounds: AgentRoundStore = default_round_store, lineage: LineageStore = default_lineage_store, objects: AgentObjectStores = default_object_stores, runs: PersistentRunStore = default_run_store, artifacts: PersistentEvaluationArtifactStore = default_evaluation_artifact_store, plans: ConfirmedPlanStore = confirmed_plan_store):
        self.sessions, self.rounds, self.lineage, self.objects = sessions, rounds, lineage, objects
        self.runs, self.artifacts, self.plans = runs, artifacts, plans

    def create_session(self, request: AgentSessionCreateRequest) -> AgentSession:
        persisted = self.plans.get_latest_record(request.confirmed_plan_id)
        confirmed = persisted.to_confirmed_plan()
        if confirmed is None:
            raise AgentServiceError("CONFIRMED_PLAN_REQUIRED", "自主优化必须基于已确认的实验方案。")
        plan = confirmed.experiment_plan
        if request.goal.dataset_ref.dataset_id != plan.dataset_id or request.goal.dataset_ref.target != plan.target_column:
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
        session = AgentSession(status="awaiting_authorization", goal=request.goal, authorization=authorization, confirmed_plan_id=request.confirmed_plan_id)
        self.sessions.save(session.session_id, session)
        self._event(session, None, "session_created", "session", session.session_id, "user", "SESSION_CREATED", "已创建自主优化Session，等待用户授权。")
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
        existing = self.rounds.list_session(session_id)
        ready = existing[-1] if existing and existing[-1].status == "ready" and existing[-1].run_id is None else None
        if ready is not None:
            round_value = ready
            candidate = self.objects.candidate_plans.get(ready.candidate_plan_id)
            if candidate is None: raise AgentServiceError("CANDIDATE_PLAN_MISSING", "Dry Run候选方案不可用。", 500)
        else:
            dry = self.dry_run(session_id)
            round_value, candidate = dry.round, dry.candidate_plan
        executable = self._compile(candidate)
        estimated_trials = self._estimated_trials(executable)
        remaining_trials = session.authorization.budget_grant.max_total_trials - session.budget_consumption.trials_used
        if estimated_trials > remaining_trials:
            return self._stop_before_run_for_budget(
                session,
                round_value,
                required_trials=estimated_trials,
                remaining_trials=remaining_trials,
            )
        self.objects.executable_plans.save(executable.executable_plan_id, executable)
        for action_id in round_value.action_ids:
            action_value = self.objects.actions.get(action_id)
            if action_value: self.objects.actions.save(action_id, action_value.model_copy(update={"status": "consumed"}))
        self._event(session, round_value.round_id, "plan_compiled", "executable_plan", executable.executable_plan_id, "compiler", "PLAN_COMPILED", "Candidate Plan已通过Constraint Validator和Plan Compiler。", [candidate.candidate_plan_id])
        round_value = round_value.model_copy(update={"status": "running", "executable_plan_id": executable.executable_plan_id, "started_at": now()})
        self.rounds.save(round_value.round_id, round_value)
        before = {item.run_id for item in self.runs.list_runs()}
        result = start_run(executable.plan, store=self.runs, artifact_store=self.artifacts, plan_id=session.confirmed_plan_id, plan_revision=self._confirmed_plan(session).revision, control_mode=session.authorization.control_mode, execution_mode="agent_optimization", confirmed_at=session.authorization.authorized_at)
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
        updates = {
            "status": "completed", "candidate_ref": candidate_ref, "comparison_result": comparison,
            "became_current_best": is_first or comparison.promotion_decision == "promote",
            "end_reason": "candidate_promoted" if is_first or comparison.promotion_decision == "promote" else "candidate_rejected", "ended_at": now(),
            "artifact_ids": [candidate_ref.artifact_id] if candidate_ref.artifact_id else [],
        }
        self.rounds.save(round_value.round_id, round_value.model_copy(update=updates))
        session = self._session(session_id)
        consumption = session.budget_consumption.model_copy(update={
            "rounds_used": session.budget_consumption.rounds_used + 1,
            "trials_used": session.budget_consumption.trials_used + self._trial_count(record),
            "runtime_minutes": session.budget_consumption.runtime_minutes + sum(item.fit_time_sec for item in result.ranking) / 60,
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
                self.run_single_round(session_id)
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
        )

    def _candidate(self, session, round_value, parent_plan, parent_plan_id):
        insights = []
        if session.current_best_ref:
            insights = OptimizationAdvisorService(self.runs, self.artifacts).get_insights(session.current_best_ref.run_id) or []
        if session.current_best_ref is None:
            action_type, operations, reason = "establish_baseline", [], "首轮执行已确认方案，建立可比较的Baseline。"
        else:
            record = self.runs.get_run(session.current_best_ref.run_id) if session.current_best_ref else None
            allowed = set(session.authorization.permission_envelope.allowed_actions)
            if parent_plan.trial_budget == "quick" and "expand_search_space" in allowed:
                action_type, operations, reason = "expand_search_space", [{"operation": "set", "field": "trial_budget", "value": "standard"}], "当前为快速搜索预算，扩大搜索范围以验证领先候选的提升空间。"
            else:
                models = [item.model_id for item in record.result.ranking[:-1]] if record and len(record.result.ranking) > 1 else []
                existing = {model.id for model in parent_plan.models.included}
                addable = [spec.model_id for spec in list_model_specs(parent_plan.task.task_type, available_only=True) if spec.model_id not in existing]
                if len(existing) < 3 and addable and "expand_model_candidates" in allowed:
                    expanded = [model.id for model in parent_plan.models.included] + [addable[0]]
                    action_type, operations, reason = "expand_model_candidates", [{"operation": "set", "field": "models", "value": expanded}], f"当前候选模型较少，新增{get_model_spec(addable[0], parent_plan.task.task_type).display_name_cn}扩大模型覆盖。"
                elif models and "remove_low_value_model" in allowed:
                    action_type, operations, reason = "remove_low_value_model", [{"operation": "set", "field": "models", "value": models}], "淘汰当前排名最低的模型，将预算集中到领先候选。"
                else:
                    raise AgentServiceError("NO_VALID_ACTION", "授权范围内没有尚未执行的合法优化动作。")
        decision = AgentDecision(round_id=round_value.round_id, insight_ids=[item.id for item in insights], decision_type=action_type, reason=reason)
        dedupe = f"{session.session_id}:{action_type}:{operations}"
        if any(item.deduplication_key == dedupe and item.status not in {"failed", "cancelled"} for item in self.objects.actions.list()):
            raise AgentServiceError("DUPLICATE_ACTION", "相同Agent Action已经生成，禁止重复执行。")
        required_permission = {"expand_search_space": "search_space", "remove_low_value_model": "models", "expand_model_candidates": "models"}.get(action_type)
        action = AgentAction(decision_id=decision.decision_id, round_id=round_value.round_id, action_type=action_type, trigger={"insight_ids": decision.insight_ids, "reason": reason}, target_fields=[op.get("field") for op in operations], operations=operations, permission_required=[required_permission] if required_permission else [], estimated_cost={"additional_trials": min(30, session.authorization.budget_grant.max_total_trials - session.budget_consumption.trials_used), "expected_runtime_minutes": 20}, expected_effect={"target_metric": self._primary(session).metric, "direction": "increase", "confidence_source": "rule_based_heuristic", "rationale": reason}, risk_level="low", deduplication_key=dedupe)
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
        constraint = validate_plan_constraints(plan, self._constraints(session, parent_plan))
        if not permission["allowed"]: raise AgentServiceError("AUTHORIZATION_REQUIRED", "Action超出授权范围。")
        if not constraint.valid: raise AgentServiceError("CONSTRAINT_FAILED", "Candidate Plan未通过Constraint Validator。")
        action = action.model_copy(update={"status": "validated", "permission_result": permission})
        candidate = CandidatePlan(round_id=round_value.round_id, parent_plan_id=parent_plan_id, action_ids=[action.action_id], plan=plan, permission_report=permission, constraint_report=constraint.model_dump(mode="json"))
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

    def _parent_plan(self, session):
        if session.current_best_ref:
            executable = self.objects.executable_plans.get(session.current_best_ref.plan_id)
            if executable is not None:
                return executable.plan, executable.executable_plan_id
        return self._confirmed_plan(session).experiment_plan, session.confirmed_plan_id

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
        required = self._required_satisfied(session, artifact, best.score)
        return CandidateReference(session_id=session.session_id, round_id=round_value.round_id, dataset_ref=session.goal.dataset_ref, plan_id=executable.executable_plan_id, run_id=record.run_id, model_id=result.best_model, artifact_id=f"{record.run_id}:{result.best_model}" if artifact else None, metric=best.metric, metric_direction="minimize" if best.metric.lower() in {"rmse", "mae", "mse"} else "maximize", validation=executable.plan.validation.strategy, primary_score=best.score, cv_std=std, required_objectives_satisfied=required, risk_codes=[item.code for item in artifact.warnings] if artifact else [])

    def _compare(self, session, candidate):
        current = session.current_best_ref
        if current is None: return ComparisonResult(comparable=True, required_objectives_satisfied=candidate.required_objectives_satisfied, primary_delta=None, promotion_decision="promote", reasons=["首轮候选建立Baseline和Current Best。"])
        comparable = current.dataset_ref == candidate.dataset_ref and current.metric == candidate.metric and current.validation == candidate.validation
        delta = candidate.primary_score - current.primary_score if candidate.metric_direction == "maximize" else current.primary_score - candidate.primary_score
        promote = comparable and candidate.required_objectives_satisfied and delta >= session.goal.minimum_primary_delta
        return ComparisonResult(comparable=comparable, required_objectives_satisfied=candidate.required_objectives_satisfied, primary_delta=delta if comparable else None, cv_std_delta=(candidate.cv_std - current.cv_std) if candidate.cv_std is not None and current.cv_std is not None else None, promotion_decision="promote" if promote else "keep_current", reasons=["主指标达到最小提升阈值。" if promote else "未达到晋升阈值，保留当前最佳候选。"])

    def _stop(self, session):
        auth = session.authorization; budget = auth.budget_grant; used = session.budget_consumption
        if auth.status != "active": return StopResolution(primary_reason="authorization_revoked", terminal=True)
        if session.current_best_ref and session.current_best_ref.required_objectives_satisfied and self._primary_target_met(session, session.current_best_ref): return StopResolution(primary_reason="goal_achieved", terminal=True, evidence=[session.current_best_ref.reference_id])
        if used.rounds_used >= budget.max_rounds or used.trials_used >= budget.max_total_trials or used.runtime_minutes >= budget.max_runtime_minutes: return StopResolution(primary_reason="budget_exhausted", terminal=True, evidence=[f"rounds={used.rounds_used}", f"trials={used.trials_used}"])
        if used.consecutive_failures >= budget.max_consecutive_failures: return StopResolution(primary_reason="consecutive_failures", terminal=True)
        if used.rounds_used >= 2:
            rounds = self.rounds.list_session(session.session_id)
            if rounds[-1].comparison_result and (rounds[-1].comparison_result.primary_delta or 0) < session.goal.minimum_primary_delta: return StopResolution(primary_reason="no_meaningful_improvement", terminal=True, evidence=[rounds[-1].round_id])
        return None

    def _required_satisfied(self, session, artifact, primary_score):
        metrics = dict(artifact.scalar_metrics) if artifact else {}; metrics.setdefault(self._primary(session).metric, primary_score)
        for obj in session.goal.objectives:
            if obj.priority != "required": continue
            value = metrics.get(obj.metric)
            if value is None or (obj.operator == ">=" and value + obj.tolerance < obj.target_value) or (obj.operator == "<=" and value - obj.tolerance > obj.target_value): return False
        return True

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
            len(iter_param_grid(model.id, plan.task.task_type, plan.trial_budget))
            for model in plan.models.included
            if any(item.get("id") == model.id for item in executable.compile_feedback.get("executed_models", []))
        )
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
