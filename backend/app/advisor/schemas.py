from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class AdvisorModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SuggestionRequest(AdvisorModel):
    mode: Literal["rule", "llm"] = "llm"
    experiment_goal: Optional[str] = Field(default=None, max_length=2000)


class EvidenceReference(AdvisorModel):
    source: str
    field: Optional[str] = None
    summary: str


class SuggestionObservation(AdvisorModel):
    kind: Literal["observed_fact", "inferred_issue", "recommendation"]
    message: str
    evidence: list[str] = Field(default_factory=list)


DeltaType = Literal[
    "add_candidate_model",
    "remove_candidate_model",
    "adjust_search_budget",
    "adjust_model_search_space",
    "adjust_trial_allocation",
    "adjust_model_complexity",
    "class_weight",
    "threshold_tuning",
    "rerun",
    "generate_artifact",
]


class ProposedChange(AdvisorModel):
    """A non-executable OptimizationProposal delta.

    ``field`` and ``operation`` remain in V1 for backwards-compatible clients;
    policy decisions are based on ``delta_type`` and the complete payload.
    """

    change_id: str
    delta_type: DeltaType = "adjust_model_search_space"
    field: Literal[
        "models", "search_budget", "search_space", "trial_allocation", "model_complexity",
        "class_weight", "threshold", "rerun", "report", "model_package",
        "deployment_validation", "metric", "validation",
    ]
    operation: Literal["add", "remove", "decrease", "reallocate", "narrow", "expand", "set", "review", "create", "replace", "increase"]
    proposed_value: Any = None
    reason: str
    evidence: list[str] = Field(default_factory=list)
    estimated_trial_delta: int = Field(default=0, le=0)
    requires_reauthorization: bool = True
    executable: Literal[False] = False


class PolicyGateResult(AdvisorModel):
    passed: bool
    rule_version: Literal["proposal-policy-v1"] = "proposal-policy-v1"
    checked_rules: list[str]
    rejection_reasons: list[str] = Field(default_factory=list)


class LLMExperimentSuggestion(AdvisorModel):
    """OptimizationProposal V1 wire format.

    The legacy endpoint name is retained so saved P2 Alpha records remain
    readable. New clients should present this object as an optimization proposal.
    """

    schema_version: Literal["1.0"] = "1.0"
    proposal_id: str
    suggestion_id: str
    source_run_id: str
    source_agent_session_id: Optional[str] = None
    provider: str
    model: str
    created_at: datetime
    input_summary_hash: str
    llm_usage: dict[str, Any]
    safety_mode: Literal["summary_only_human_gated"] = "summary_only_human_gated"
    observations: list[SuggestionObservation]
    risks: list[str]
    proposed_deltas: list[ProposedChange]
    proposed_changes: list[ProposedChange]
    expected_benefits: list[str]
    expected_costs: list[str]
    evidence_refs: list[EvidenceReference]
    evidence_references: list[EvidenceReference]
    forbidden_changes_detected: list[str]
    policy_gate_result: PolicyGateResult
    validation_status: Literal["policy_passed", "policy_rejected", "candidate_validated", "candidate_validation_failed"]
    validation_required: list[str]
    limitations: list[str]
    status: Literal["draft", "rejected", "converted", "auto_adopted", "abandoned"]
    can_create_draft: bool
    adopted_by_agent: bool = False
    fallback_code: Optional[Literal[
        "llm_not_configured", "llm_unavailable", "llm_call_failed",
        "llm_timeout", "llm_invalid_json", "llm_invalid_schema",
    ]] = None
    fallback_reason: Optional[str] = None


OptimizationProposal = LLMExperimentSuggestion


class CandidateDraftRequest(AdvisorModel):
    selected_change_ids: list[str] = Field(default_factory=list)
    overrides: dict[str, Any] = Field(default_factory=dict)
    confirmed_by_user: Optional[bool] = None


class CandidateDraftResponse(AdvisorModel):
    proposal_id: str
    suggestion_id: str
    source_run_id: str
    source_plan_id: str
    original_plan: dict[str, Any]
    applied_changes: list[ProposedChange]
    reasons: list[str]
    evidence_references: list[EvidenceReference]
    risks: list[str]
    requires_reauthorization: bool
    validation_chain: list[str]
    dataset: dict[str, Any]
    review: dict[str, Any]
    preview: dict[str, Any]
    next_step: Literal["plan_preview"] = "plan_preview"
    executable: Literal[False] = False
