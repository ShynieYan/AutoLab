from app.planner.constraints import ResolvedExperimentConstraints, resolve_experiment_constraints
from app.schemas.p1 import ExperimentControl, FieldConstraint
from tests.planner.factories import make_draft


def test_old_defaults_are_not_inferred_as_explicit_hybrid_values() -> None:
    resolved = resolve_experiment_constraints(make_draft(), ExperimentControl(mode="hybrid"))

    assert all(not item.locked for item in resolved.fields.values())
    assert resolved.fields["metric"].source == "planner"
    assert resolved.fields["search_budget"].value is None


def test_hybrid_locks_explicit_metric_validation_models_and_budget() -> None:
    draft = make_draft(
        metric="macro_f1",
        validation_strategy="k_fold",
        selection_mode="manual",
        selected_models=["Random Forest", "logistic-regression"],
        trial_budget="standard",
    )
    control = ExperimentControl(
        mode="hybrid",
        metric_constraint=FieldConstraint(source="user"),
        validation_constraint=FieldConstraint(source="user"),
        model_constraint=FieldConstraint(source="user"),
        search_constraint=FieldConstraint(source="user"),
    )

    resolved = resolve_experiment_constraints(draft, control)

    assert all(item.locked for item in resolved.fields.values())
    assert resolved.fields["model_selection"].value == ["logistic_regression", "random_forest"]
    assert resolved.fields["search_budget"].value == "standard"


def test_explicit_standard_is_distinct_from_default_standard() -> None:
    default = resolve_experiment_constraints(
        make_draft(trial_budget="standard"), ExperimentControl(mode="hybrid")
    )
    explicit = resolve_experiment_constraints(
        make_draft(trial_budget="standard"),
        ExperimentControl(mode="hybrid", search_constraint=FieldConstraint(source="user")),
    )

    assert default.fields["search_budget"].locked is False
    assert explicit.fields["search_budget"].locked is True


def test_ai_auto_only_locks_an_explicitly_locked_user_value() -> None:
    draft = make_draft(metric="f1", validation_strategy="k_fold")
    control = ExperimentControl(
        mode="ai_auto",
        metric_constraint=FieldConstraint(source="user", locked=True),
        validation_constraint=FieldConstraint(source="user", locked=False),
    )

    resolved = resolve_experiment_constraints(draft, control)

    assert resolved.fields["metric"].locked is True
    assert resolved.fields["validation"].locked is False


def test_auto_sentinel_is_not_locked_even_when_marked_user() -> None:
    resolved = resolve_experiment_constraints(
        make_draft(metric="auto"),
        ExperimentControl(mode="hybrid", metric_constraint=FieldConstraint(source="user")),
    )

    assert resolved.fields["metric"].locked is False
    assert resolved.fields["metric"].source == "planner"


def test_expert_marks_missing_configuration_without_filling_defaults() -> None:
    resolved = resolve_experiment_constraints(make_draft(), ExperimentControl(mode="expert"))

    assert all(item.value is None for item in resolved.fields.values())
    assert all(item.source == "default" for item in resolved.fields.values())


def test_resolved_constraints_json_round_trip_preserves_locks() -> None:
    resolved = resolve_experiment_constraints(
        make_draft(metric="f1"),
        ExperimentControl(mode="hybrid", metric_constraint=FieldConstraint(source="user")),
    )

    restored = ResolvedExperimentConstraints.model_validate_json(resolved.model_dump_json())

    assert restored == resolved
    assert restored.fields["metric"].locked is True
