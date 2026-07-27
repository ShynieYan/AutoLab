from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.advisor.schemas import ProposedChange


DELTA_ACTION_MAP = {
    "add_candidate_model": "expand_model_candidates",
    "remove_candidate_model": "remove_low_value_model",
    "adjust_search_budget": "allocate_model_trials",
    "adjust_model_search_space": "expand_model_search_space",
    "adjust_trial_allocation": "allocate_model_trials",
    "adjust_model_complexity": "reduce_model_complexity",
    "class_weight": "set_class_weight_policy",
    "threshold_tuning": "tune_decision_threshold",
}


@dataclass(frozen=True)
class NormalizedGuidance:
    accepted: list[dict[str, Any]]
    rejected: list[dict[str, Any]]


def normalize_proposal_deltas(
    deltas: list[ProposedChange],
    *,
    allowed_actions: set[str],
    remaining_trials: int,
    session_adopted_count: int,
) -> NormalizedGuidance:
    """Convert proposal deltas to inert Agent candidates, never AgentAction.

    Actual AgentAction construction remains owned by AgentService after all
    permission, validation, compiler and budget checks.
    """
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    if session_adopted_count >= 2:
        return NormalizedGuidance([], [{"reason": "session_llm_action_limit", "change_id": item.change_id} for item in deltas])
    for item in deltas:
        action_type = DELTA_ACTION_MAP.get(item.delta_type)
        reason = None
        if action_type is None:
            reason = "delta_not_in_automatic_whitelist"
        elif action_type not in allowed_actions:
            reason = "action_not_authorized"
        elif not item.evidence:
            reason = "evidence_insufficient"
        elif item.estimated_trial_delta > remaining_trials:
            reason = "budget_check_failed"
        elif item.operation == "increase" or item.estimated_trial_delta > 0:
            reason = "total_budget_increase_forbidden"
        if reason:
            rejected.append({"change_id": item.change_id, "delta_type": item.delta_type, "reason": reason})
            continue
        accepted.append({
            "change_id": item.change_id,
            "delta_type": item.delta_type,
            "action_type": action_type,
            "field": item.field,
            "operation": item.operation,
            "proposed_value": item.proposed_value,
            "reason": item.reason,
            "evidence": item.evidence,
            "estimated_trial_delta": item.estimated_trial_delta,
        })
        break  # hard limit: at most one adopted LLM action per round
    for item in deltas:
        if item.change_id not in {value["change_id"] for value in accepted + rejected}:
            rejected.append({"change_id": item.change_id, "delta_type": item.delta_type, "reason": "round_llm_action_limit"})
    return NormalizedGuidance(accepted, rejected)


def conservative_match(candidate: dict[str, Any], rule_action_type: str) -> bool:
    """LLM guidance may steer a round only when it agrees with the safe rule path."""
    return candidate.get("action_type") == rule_action_type


def classify_non_adoption(*, policy_passed: bool, adoptable_delta_count: int) -> str:
    """Return the precise audit reason after a Proposal was generated."""
    if not policy_passed:
        return "policy_rejected"
    if adoptable_delta_count == 0:
        return "no_adoptable_delta"
    return "no_matching_safe_candidate"
