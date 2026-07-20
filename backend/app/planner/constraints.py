from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.p0 import ExperimentDraft
from app.schemas.p1 import ExperimentControl, ExperimentControlMode, FieldConstraint


ControlField = Literal["metric", "validation", "model_selection", "search_budget"]
DecisionSource = Literal["user", "planner", "default"]

CONTROL_FIELDS: tuple[ControlField, ...] = (
    "metric",
    "validation",
    "model_selection",
    "search_budget",
)


class ResolvedFieldConstraint(BaseModel):
    field: ControlField
    source: DecisionSource
    locked: bool
    value: Optional[Any] = None
    reason: Optional[str] = None


class ResolvedExperimentConstraints(BaseModel):
    mode: ExperimentControlMode
    fields: dict[ControlField, ResolvedFieldConstraint] = Field(default_factory=dict)


def resolve_experiment_constraints(
    draft: ExperimentDraft,
    control: ExperimentControl,
) -> ResolvedExperimentConstraints:
    """Resolve P1 control metadata without changing the P0 draft or planner.

    ``FieldConstraint.source`` is the stable explicit/default signal. This avoids
    inferring user intent from a Draft value that may simply be a P0 default.
    """

    values: dict[ControlField, Optional[Any]] = {
        "metric": _non_auto(draft.metric),
        "validation": _non_auto(draft.validation_strategy),
        "model_selection": _selected_model_ids(draft),
        "search_budget": draft.trial_budget,
    }
    metadata: dict[ControlField, FieldConstraint] = {
        "metric": control.metric_constraint,
        "validation": control.validation_constraint,
        "model_selection": control.model_constraint,
        "search_budget": control.search_constraint,
    }

    fields: dict[ControlField, ResolvedFieldConstraint] = {}
    for field in CONTROL_FIELDS:
        value = values[field]
        constraint = metadata[field]
        explicit = constraint.source == "user" and _has_explicit_value(field, value, draft)
        locked = _is_locked(control.mode, constraint, explicit)

        if explicit:
            reason = _explicit_reason(control.mode, locked)
            source: DecisionSource = "user"
        elif control.mode == "expert":
            reason = "Expert mode requires an explicit user value and does not permit Planner autofill."
            source = "default"
            value = None
        else:
            reason = "No explicit user value; Planner may select this field."
            source = "planner"
            value = None

        fields[field] = ResolvedFieldConstraint(
            field=field,
            source=source,
            locked=locked,
            value=value,
            reason=reason,
        )

    return ResolvedExperimentConstraints(mode=control.mode, fields=fields)


def _is_locked(mode: ExperimentControlMode, constraint: FieldConstraint, explicit: bool) -> bool:
    if not explicit:
        return False
    if mode in {"hybrid", "expert"}:
        return True
    return constraint.locked


def _has_explicit_value(field: ControlField, value: Optional[Any], draft: ExperimentDraft) -> bool:
    if value is None:
        return False
    if field == "model_selection":
        return draft.selection_mode == "manual" and bool(value)
    return True


def _non_auto(value: Optional[str]) -> Optional[str]:
    if value is None or not value.strip() or value.strip().lower() == "auto":
        return None
    return value


def _selected_model_ids(draft: ExperimentDraft) -> Optional[list[str]]:
    if draft.selection_mode != "manual" or not draft.selected_models:
        return None
    return sorted({_normalize_model_id(model) for model in draft.selected_models})


def _normalize_model_id(model: str) -> str:
    return model.strip().lower().replace(" ", "_").replace("-", "_")


def _explicit_reason(mode: ExperimentControlMode, locked: bool) -> str:
    if locked:
        return f"Explicit user value is locked by {mode} control semantics."
    return "Explicit user value is advisory in AI Auto mode and may be changed by Planner."
