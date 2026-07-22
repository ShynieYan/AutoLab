from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class AdvisorModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SuggestionRequest(AdvisorModel):
    mode: Literal["rule", "llm"] = "rule"
    experiment_goal: Optional[str] = Field(default=None, max_length=2000)


class EvidenceReference(AdvisorModel):
    source: str
    field: Optional[str] = None
    summary: str


class SuggestionObservation(AdvisorModel):
    kind: Literal["observed_fact", "inferred_issue", "recommendation"]
    message: str
    evidence: list[str] = Field(default_factory=list)


class ProposedChange(AdvisorModel):
    change_id: str
    field: Literal["models", "search_budget", "metric", "validation", "reproduce", "model_package", "deployment_validation", "data_risk_review"]
    operation: Literal["replace", "increase", "decrease", "review", "create"]
    proposed_value: Any = None
    reason: str
    evidence: list[str] = Field(default_factory=list)
    requires_reauthorization: bool = True
    executable: Literal[False] = False


class LLMExperimentSuggestion(AdvisorModel):
    schema_version: Literal["1.0"] = "1.0"
    suggestion_id: str
    source_run_id: str
    provider: str
    model: str
    created_at: datetime
    input_summary_hash: str
    llm_usage: dict[str, Any]
    safety_mode: Literal["summary_only_human_gated"] = "summary_only_human_gated"
    observations: list[SuggestionObservation]
    risks: list[str]
    proposed_changes: list[ProposedChange]
    expected_benefits: list[str]
    expected_costs: list[str]
    validation_required: list[str]
    forbidden_changes_detected: list[str]
    evidence_references: list[EvidenceReference]
    limitations: list[str]
    status: Literal["draft", "rejected", "converted", "abandoned"]
    can_create_draft: bool
    fallback_reason: Optional[str] = None


class CandidateDraftRequest(AdvisorModel):
    selected_change_ids: list[str] = Field(default_factory=list)
    overrides: dict[str, Any] = Field(default_factory=dict)


class CandidateDraftResponse(AdvisorModel):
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
