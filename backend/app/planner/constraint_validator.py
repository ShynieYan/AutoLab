from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.planner.constraints import CONTROL_FIELDS, ControlField, ResolvedExperimentConstraints
from app.planner.schemas import ExperimentPlan


class ConstraintViolation(BaseModel):
    field: str
    code: str
    expected: Optional[Any] = None
    actual: Optional[Any] = None
    message: str
    severity: Literal["warning", "error"] = "error"


class ConstraintValidationResult(BaseModel):
    valid: bool
    violations: list[ConstraintViolation] = Field(default_factory=list)


def validate_plan_constraints(
    candidate_plan: ExperimentPlan,
    resolved_constraints: ResolvedExperimentConstraints,
) -> ConstraintValidationResult:
    violations: list[ConstraintViolation] = []
    actual_values = _candidate_values(candidate_plan)

    for field in CONTROL_FIELDS:
        constraint = resolved_constraints.fields.get(field)
        if constraint is None:
            violations.append(
                ConstraintViolation(
                    field=field,
                    code="CONSTRAINT_METADATA_MISSING",
                    actual=actual_values[field],
                    message=f"Resolved constraint metadata for {field} is missing.",
                )
            )
            continue

        if resolved_constraints.mode == "expert" and constraint.source != "user":
            violations.append(
                ConstraintViolation(
                    field=field,
                    code="MISSING_REQUIRED_EXPERT_CONFIGURATION",
                    expected="explicit_user_value",
                    actual=actual_values[field],
                    message=f"Expert mode requires an explicit user value for {field}; Planner autofill is not allowed.",
                )
            )
            continue

        if constraint.locked and not _values_equal(field, constraint.value, actual_values[field]):
            violations.append(
                ConstraintViolation(
                    field=field,
                    code=_locked_violation_code(field),
                    expected=constraint.value,
                    actual=actual_values[field],
                    message=f"Candidate plan changed locked field {field}.",
                )
            )

    violations.extend(_missing_candidate_fields(actual_values))
    return ConstraintValidationResult(
        valid=not any(item.severity == "error" for item in violations),
        violations=violations,
    )


def _candidate_values(plan: ExperimentPlan) -> dict[ControlField, Any]:
    return {
        "metric": plan.metric.primary,
        "validation": plan.validation.strategy,
        "model_selection": sorted({model.id for model in plan.models.included}),
        "search_budget": plan.trial_budget,
    }


def _values_equal(field: ControlField, expected: Any, actual: Any) -> bool:
    if field == "model_selection":
        return set(expected or []) == set(actual or [])
    return expected == actual


def _locked_violation_code(field: ControlField) -> str:
    return {
        "metric": "LOCKED_METRIC_CHANGED",
        "validation": "LOCKED_VALIDATION_CHANGED",
        "model_selection": "LOCKED_MODEL_SELECTION_CHANGED",
        "search_budget": "LOCKED_SEARCH_BUDGET_CHANGED",
    }[field]


def _missing_candidate_fields(values: dict[ControlField, Any]) -> list[ConstraintViolation]:
    missing: list[ConstraintViolation] = []
    for field, value in values.items():
        if value is None or value == "" or (field == "model_selection" and not value):
            missing.append(
                ConstraintViolation(
                    field=field,
                    code="MISSING_REQUIRED_PLAN_FIELD",
                    expected="non_empty_value",
                    actual=value,
                    message=f"Candidate plan is missing required field {field}.",
                )
            )
    return missing
