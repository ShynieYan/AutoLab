from pydantic import BaseModel

from app.planner.constraint_validator import ConstraintValidationResult, validate_plan_constraints
from app.planner.constraints import ResolvedExperimentConstraints, resolve_experiment_constraints
from app.planner.schemas import ExperimentPlan
from app.schemas.p0 import ExperimentDraft
from app.schemas.p1 import ExperimentControl


class ControlledPlanReview(BaseModel):
    constraints: ResolvedExperimentConstraints
    validation: ConstraintValidationResult


def prepare_planner_constraints(
    draft: ExperimentDraft,
    control: ExperimentControl,
) -> ResolvedExperimentConstraints:
    """Build immutable permission context for a future controlled Planner call."""

    return resolve_experiment_constraints(draft, control)


def review_candidate_plan(
    candidate_plan: ExperimentPlan,
    resolved_constraints: ResolvedExperimentConstraints,
) -> ControlledPlanReview:
    """Review a candidate without mutating it or silently restoring locked values."""

    return ControlledPlanReview(
        constraints=resolved_constraints,
        validation=validate_plan_constraints(candidate_plan, resolved_constraints),
    )
