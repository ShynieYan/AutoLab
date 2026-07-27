from datetime import datetime, timezone
from typing import Any, Literal, Optional, Union
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.planner.schemas import ExperimentPlan


def utcnow():
    return datetime.now(timezone.utc)


class FrozenModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class VersionRef(FrozenModel):
    id: str
    revision: int = Field(ge=1)


class DatasetRef(FrozenModel):
    dataset_id: str
    dataset_version: str = "current"
    target: str
    group: Optional[str] = None
    feature_schema_hash: Optional[str] = None


class GoalObjective(FrozenModel):
    objective_id: str
    metric: str
    operator: Literal[">=", "<=", "maximize", "minimize"]
    target_value: Optional[float] = None
    priority: Literal["required", "primary", "secondary"]
    tolerance: float = Field(default=0.005, ge=0)
    aggregation: Literal["mean", "min", "max", "worst_group"] = "mean"
    reason: str

    @model_validator(mode="after")
    def target_required_for_threshold(self):
        if self.operator in {">=", "<="} and self.target_value is None:
            raise ValueError("Threshold objective requires target_value.")
        return self


class GoalConstraint(FrozenModel):
    constraint_id: str
    type: Literal["data", "method", "resource", "risk"]
    field: str
    operator: Literal["==", "!=", ">=", "<=", "in", "not_in"]
    value: Any
    hard: bool = True


class ExperimentGoal(FrozenModel):
    schema_version: Literal["1.0"] = "1.0"
    goal_id: str = Field(default_factory=lambda: f"goal_{uuid4().hex}")
    revision: int = Field(default=1, ge=1)
    status: Literal["draft", "frozen", "superseded"] = "frozen"
    research_purpose: Literal["performance_optimization", "model_validation", "deployment_optimization", "error_analysis", "robustness_validation", "feature_analysis"] = "performance_optimization"
    optimization_template: Literal["performance", "stability", "minority", "deployment", "custom"] = "performance"
    dataset_ref: DatasetRef
    objectives: list[GoalObjective]
    constraints: list[GoalConstraint] = Field(default_factory=list)
    minimum_primary_delta: float = Field(default=0.005, ge=0)
    created_by: str = "user"
    created_at: datetime = Field(default_factory=utcnow)
    frozen_at: datetime = Field(default_factory=utcnow)
    supersedes_revision: Optional[int] = None

    @model_validator(mode="after")
    def objective_policy(self):
        if sum(item.priority == "primary" for item in self.objectives) != 1:
            raise ValueError("Exactly one primary objective is required.")
        return self


class BudgetGrant(FrozenModel):
    max_rounds: int = Field(default=3, ge=1, le=3)
    max_total_trials: int = Field(default=100, ge=1, le=100)
    max_runtime_minutes: float = Field(default=120, gt=0)
    max_consecutive_failures: int = Field(default=2, ge=1)


class PermissionEnvelope(FrozenModel):
    mutable_fields: list[str] = Field(default_factory=lambda: ["models", "search_space", "trial_allocation", "model_complexity", "class_imbalance"])
    locked_fields: list[str] = Field(default_factory=lambda: ["dataset", "target", "group", "metric", "validation", "features"])
    allowed_actions: list[str] = Field(default_factory=lambda: ["establish_baseline", "remove_low_value_model", "expand_model_candidates", "expand_search_space", "narrow_search_space", "expand_model_search_space", "narrow_model_search_space", "reduce_model_complexity", "increase_model_complexity", "allocate_model_trials", "set_class_weight_policy", "tune_decision_threshold", "class_imbalance_strategy_preview"])
    reauthorization_actions: list[str] = Field(default_factory=lambda: ["change_metric", "change_validation", "increase_session_budget"])
    prohibited_actions: list[str] = Field(default_factory=lambda: ["change_target", "modify_label", "modify_raw_data", "bypass_group_validation", "deploy_model"])


class StopCondition(FrozenModel):
    reason: str
    priority: int
    terminal: bool
    minimum_delta: Optional[float] = None
    patience_rounds: Optional[int] = None


class StopPolicy(FrozenModel):
    schema_version: Literal["1.0"] = "1.0"
    stop_policy_id: str = Field(default_factory=lambda: f"stop_{uuid4().hex}")
    revision: int = Field(default=1, ge=1)
    conditions: list[StopCondition] = Field(default_factory=lambda: [
        StopCondition(reason="user_cancelled", priority=1000, terminal=True),
        StopCondition(reason="risk_boundary_reached", priority=900, terminal=True),
        StopCondition(reason="authorization_required", priority=850, terminal=False),
        StopCondition(reason="execution_failed", priority=800, terminal=True),
        StopCondition(reason="goal_achieved", priority=700, terminal=True),
        StopCondition(reason="budget_exhausted", priority=650, terminal=True),
        StopCondition(reason="no_valid_action", priority=600, terminal=True),
        StopCondition(reason="no_meaningful_improvement", priority=550, terminal=True, minimum_delta=0.005, patience_rounds=2),
    ])
    conflict_resolution: Literal["highest_priority_primary_reason"] = "highest_priority_primary_reason"
    created_at: datetime = Field(default_factory=utcnow)


class AgentAuthorization(FrozenModel):
    schema_version: Literal["1.0"] = "1.0"
    authorization_id: str = Field(default_factory=lambda: f"auth_{uuid4().hex}")
    revision: int = Field(default=1, ge=1)
    goal_ref: VersionRef
    confirmed_plan_id: str
    interaction_mode: Literal["assistant", "agent"] = "agent"
    approval_policy: Literal["every_action", "boundary_only", "session_only"] = "boundary_only"
    control_mode: Literal["ai_auto", "hybrid", "expert"] = "hybrid"
    dataset_scope: DatasetRef
    permission_envelope: PermissionEnvelope = Field(default_factory=PermissionEnvelope)
    budget_grant: BudgetGrant = Field(default_factory=BudgetGrant)
    stop_policy: StopPolicy = Field(default_factory=StopPolicy)
    authorized_by: str = "user"
    authorized_at: datetime = Field(default_factory=utcnow)
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    status: Literal["active", "revoked", "expired", "superseded"] = "active"

    @model_validator(mode="after")
    def compatible_modes(self):
        if self.interaction_mode == "assistant" and self.approval_policy != "every_action":
            raise ValueError("Assistant mode requires every_action approval.")
        return self


class BudgetConsumption(BaseModel):
    rounds_used: int = 0
    trials_used: int = 0
    runtime_minutes: float = 0
    peak_memory_kb: Optional[int] = None
    consecutive_failures: int = 0


class BaselineReference(FrozenModel):
    reference_id: str = Field(default_factory=lambda: f"ref_{uuid4().hex}")
    reference_type: Literal["baseline"] = "baseline"
    session_id: str
    round_id: str
    dataset_ref: DatasetRef
    plan_id: str
    run_id: str
    model_id: str
    artifact_id: Optional[str] = None
    metric: str
    metric_direction: Literal["maximize", "minimize"]
    validation: str
    primary_score: float
    cv_std: Optional[float] = None
    resource_metrics: dict[str, Any] = Field(default_factory=dict)
    required_objectives_satisfied: bool = False
    risk_codes: list[str] = Field(default_factory=list)
    objective_metrics: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utcnow)


class CandidateReference(FrozenModel):
    reference_id: str = Field(default_factory=lambda: f"ref_{uuid4().hex}")
    reference_type: Literal["candidate", "current_best"] = "candidate"
    session_id: str
    round_id: str
    dataset_ref: DatasetRef
    plan_id: str
    run_id: str
    model_id: str
    artifact_id: Optional[str] = None
    metric: str
    metric_direction: Literal["maximize", "minimize"]
    validation: str
    primary_score: float
    cv_std: Optional[float] = None
    resource_metrics: dict[str, Any] = Field(default_factory=dict)
    required_objectives_satisfied: bool = False
    risk_codes: list[str] = Field(default_factory=list)
    objective_metrics: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utcnow)


class AgentDecision(FrozenModel):
    decision_id: str = Field(default_factory=lambda: f"decision_{uuid4().hex}")
    round_id: str
    insight_ids: list[str]
    decision_type: str
    reason: str
    source: Literal["rule_based", "llm_guided"] = "rule_based"
    created_at: datetime = Field(default_factory=utcnow)


class AgentAction(BaseModel):
    action_id: str = Field(default_factory=lambda: f"action_{uuid4().hex}")
    decision_id: str
    round_id: str
    action_type: str
    source: Literal["rule_based", "llm_guided"] = "rule_based"
    provider: Optional[str] = None
    proposal_id: Optional[str] = None
    status: Literal["proposed", "permission_check", "authorization_required", "authorized", "rejected", "prohibited", "materialized", "validated", "invalidated", "consumed", "failed", "cancelled"] = "proposed"
    trigger: dict[str, Any]
    target_fields: list[str]
    operations: list[dict[str, Any]]
    permission_required: list[str]
    permission_result: Optional[dict[str, Any]] = None
    estimated_cost: dict[str, Any]
    expected_effect: dict[str, Any]
    risk_level: Literal["low", "medium", "high", "prohibited"]
    deduplication_key: str
    candidate_plan_id: Optional[str] = None
    created_at: datetime = Field(default_factory=utcnow)


class CandidatePlan(FrozenModel):
    candidate_plan_id: str = Field(default_factory=lambda: f"candidate_{uuid4().hex}")
    revision: int = 1
    round_id: str
    parent_plan_id: str
    action_ids: list[str]
    plan: ExperimentPlan
    permission_report: dict[str, Any]
    constraint_report: dict[str, Any]
    plan_deltas: list[Union["PlanDelta", "TrialAllocationDelta", "MinorityOptimizationDelta"]] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utcnow)


class PlanDelta(FrozenModel):
    operation_type: Literal["expand_model_search_space", "narrow_model_search_space", "reduce_model_complexity", "increase_model_complexity"]
    target_model_id: str
    target_parameter: str
    before_values: list[Any]
    after_values: list[Any]
    reason: str
    evidence_sources: list[str] = Field(default_factory=list)
    estimated_trial_increment: int = 0
    authorization_result: Literal["allowed", "denied"]
    validator_result: Literal["passed", "failed"]
    compiler_result: Literal["pending", "passed", "failed"] = "pending"


class TrialAllocationDelta(FrozenModel):
    operation_type: Literal["allocate_model_trials"] = "allocate_model_trials"
    target_model_id: str
    before_trials: int = Field(ge=0)
    after_trials: int = Field(ge=0, le=100)
    reason: str
    evidence_refs: list[str] = Field(default_factory=list)
    previous_rank: Optional[int] = None
    previous_score: Optional[float] = None
    cv_std: Optional[float] = None
    expected_total_trials: int = Field(ge=0, le=100)
    remaining_budget: int = Field(ge=0, le=100)
    available_parameter_combinations: int = Field(ge=0)
    expected_actual_trials: int = Field(ge=0)
    quota_limited_by_grid: bool = False
    authorization_result: Literal["allowed", "denied"]
    validator_result: Literal["passed", "failed"]
    compiler_result: Literal["pending", "passed", "failed"] = "pending"


class MinorityOptimizationDelta(FrozenModel):
    operation_type: Literal["set_class_weight_policy", "tune_decision_threshold", "class_imbalance_strategy_preview"]
    target_model_id: str
    target_class_label: str
    before: Any
    after: Any
    reason: str
    evidence_refs: list[str] = Field(default_factory=list)
    expected_effect: dict[str, Any] = Field(default_factory=dict)
    precision_recall_tradeoff: dict[str, Any] = Field(default_factory=dict)
    risk_notice: str
    authorization_result: Literal["allowed", "denied"]
    validator_result: Literal["passed", "failed"]
    compiler_result: Literal["pending", "passed", "failed"] = "pending"


class ExecutablePlan(FrozenModel):
    executable_plan_id: str = Field(default_factory=lambda: f"executable_{uuid4().hex}")
    revision: int = 1
    candidate_plan_id: str
    plan: ExperimentPlan
    compile_feedback: dict[str, Any]
    config_preview: dict[str, Any]
    created_at: datetime = Field(default_factory=utcnow)


class GuardrailResult(FrozenModel):
    guardrail_id: str
    label: str
    status: Literal["satisfied", "violated", "evidence_missing", "unsupported"]
    actual_value: Optional[float] = None
    threshold: Optional[float] = None
    class_label: Optional[str] = None
    reason: str
    required: bool = True


class ComparisonResult(FrozenModel):
    comparable: bool
    required_objectives_satisfied: bool
    primary_delta: Optional[float] = None
    cv_std_delta: Optional[float] = None
    resource_constraints_satisfied: bool = True
    promotion_decision: Literal["promote", "keep_current", "reject"]
    reasons: list[str] = Field(default_factory=list)
    guardrails: list[GuardrailResult] = Field(default_factory=list)
    template: Literal["performance", "stability", "minority", "deployment", "custom"] = "performance"
    deployment_friendly: bool = False


class ParetoCandidateSummary(FrozenModel):
    category: Literal["performance", "stability", "deployment", "minority"]
    label: str
    status: Literal["available", "evidence_missing"]
    round_id: Optional[str] = None
    run_id: Optional[str] = None
    model_id: Optional[str] = None
    value: Optional[float] = None
    reason: str


class AgentRound(BaseModel):
    round_id: str = Field(default_factory=lambda: f"round_{uuid4().hex}")
    session_id: str
    round_number: int = Field(ge=1)
    parent_round_id: Optional[str] = None
    parent_run_id: Optional[str] = None
    status: Literal["proposed", "observing", "deciding", "action_planning", "permission_check", "authorization_required", "constraint_check", "compiling", "ready", "running", "analyzing", "comparing", "completed", "rejected", "failed", "cancelled"] = "proposed"
    round_objective: str
    insight_ids: list[str] = Field(default_factory=list)
    decision_ids: list[str] = Field(default_factory=list)
    action_ids: list[str] = Field(default_factory=list)
    candidate_plan_id: Optional[str] = None
    executable_plan_id: Optional[str] = None
    run_id: Optional[str] = None
    artifact_ids: list[str] = Field(default_factory=list)
    candidate_ref: Optional[CandidateReference] = None
    comparison_result: Optional[ComparisonResult] = None
    became_current_best: bool = False
    trials_consumed: int = 0
    runtime_minutes: float = 0
    end_reason: Optional[str] = None
    llm_guidance: Optional[dict[str, Any]] = None
    created_at: datetime = Field(default_factory=utcnow)
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None


class StopResolution(FrozenModel):
    primary_reason: str
    secondary_reasons: list[str] = Field(default_factory=list)
    terminal: bool
    resolved_at: datetime = Field(default_factory=utcnow)
    evidence: list[str] = Field(default_factory=list)


class AgentSession(BaseModel):
    session_id: str = Field(default_factory=lambda: f"session_{uuid4().hex}")
    session_version: int = Field(default=1, ge=1)
    status: Literal["draft", "awaiting_authorization", "authorized", "initializing", "running", "paused", "completed", "failed", "cancelled"] = "draft"
    goal: ExperimentGoal
    authorization: AgentAuthorization
    confirmed_plan_id: str
    agent_optimization_mode: Literal["rule_based", "llm_guided"] = "rule_based"
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    llm_actions_adopted: int = Field(default=0, ge=0, le=2)
    llm_consecutive_failures: int = Field(default=0, ge=0)
    llm_guidance_disabled: bool = False
    baseline_ref: Optional[BaselineReference] = None
    current_best_ref: Optional[CandidateReference] = None
    current_round_id: Optional[str] = None
    round_ids: list[str] = Field(default_factory=list)
    budget_consumption: BudgetConsumption = Field(default_factory=BudgetConsumption)
    stop_resolution: Optional[StopResolution] = None
    created_at: datetime = Field(default_factory=utcnow)
    started_at: Optional[datetime] = None
    paused_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    created_by: str = "user"


class LineageEvent(FrozenModel):
    lineage_event_id: str = Field(default_factory=lambda: f"lineage_{uuid4().hex}")
    session_id: str
    round_id: Optional[str] = None
    event_type: str
    entity_type: str
    entity_id: str
    timestamp: datetime = Field(default_factory=utcnow)
    actor_type: Literal["user", "rule_agent", "llm_guided", "system", "compiler", "engine"]
    reason_code: str
    reason: str
    evidence_refs: list[str] = Field(default_factory=list)
    relations: list[dict[str, str]] = Field(default_factory=list)


class AgentSessionCreateRequest(BaseModel):
    confirmed_plan_id: str
    goal: ExperimentGoal
    approval_policy: Literal["every_action", "boundary_only", "session_only"] = "boundary_only"
    budget: BudgetGrant = Field(default_factory=BudgetGrant)
    permission_envelope: PermissionEnvelope = Field(default_factory=PermissionEnvelope)
    agent_optimization_mode: Optional[Literal["rule_based", "llm_guided"]] = None


class AgentDryRunResponse(BaseModel):
    session: AgentSession
    round: AgentRound
    decision: AgentDecision
    action: AgentAction
    candidate_plan: CandidatePlan


class AgentSessionDetail(BaseModel):
    session: AgentSession
    rounds: list[AgentRound]
    decisions: list[AgentDecision]
    actions: list[AgentAction]
    candidate_plans: list[CandidatePlan]
    executable_plans: list[ExecutablePlan]
    lineage: list[LineageEvent]
    pareto_summary: list[ParetoCandidateSummary] = Field(default_factory=list)
