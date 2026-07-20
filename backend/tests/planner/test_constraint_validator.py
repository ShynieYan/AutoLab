from app.planner.constraint_validator import validate_plan_constraints
from app.planner.constraints import ResolvedExperimentConstraints, resolve_experiment_constraints
from app.planner.schemas import PlanMetric, PlanModel, PlanModels, PlanValidation
from app.schemas.p1 import ExperimentControl, FieldConstraint
from tests.planner.factories import make_draft, make_plan


def _fully_locked_constraints() -> ResolvedExperimentConstraints:
    return resolve_experiment_constraints(
        make_draft(
            metric="f1",
            validation_strategy="stratified_k_fold",
            selection_mode="manual",
            selected_models=["logistic_regression", "random_forest"],
            trial_budget="standard",
        ),
        ExperimentControl(
            mode="hybrid",
            metric_constraint=FieldConstraint(source="user"),
            validation_constraint=FieldConstraint(source="user"),
            model_constraint=FieldConstraint(source="user"),
            search_constraint=FieldConstraint(source="user"),
        ),
    )


def test_matching_locked_fields_are_valid() -> None:
    result = validate_plan_constraints(make_plan(), _fully_locked_constraints())
    assert result.valid is True
    assert result.violations == []


def test_metric_validation_models_and_budget_violations_are_all_reported() -> None:
    candidate = make_plan(
        metric=PlanMetric(primary="accuracy"),
        validation=PlanValidation(strategy="k_fold", folds=3),
        models=PlanModels(included=[PlanModel(id="svm", display_name="SVM")]),
        trial_budget="deep",
    )

    result = validate_plan_constraints(candidate, _fully_locked_constraints())

    assert result.valid is False
    assert {item.code for item in result.violations} == {
        "LOCKED_METRIC_CHANGED",
        "LOCKED_VALIDATION_CHANGED",
        "LOCKED_MODEL_SELECTION_CHANGED",
        "LOCKED_SEARCH_BUDGET_CHANGED",
    }


def test_model_whitelist_comparison_is_order_independent_but_exact() -> None:
    candidate = make_plan(
        models=PlanModels(
            included=[
                PlanModel(id="random_forest", display_name="Random Forest"),
                PlanModel(id="logistic_regression", display_name="Logistic Regression"),
            ]
        )
    )
    assert validate_plan_constraints(candidate, _fully_locked_constraints()).valid is True


def test_non_locked_field_changes_are_allowed() -> None:
    constraints = resolve_experiment_constraints(make_draft(), ExperimentControl(mode="ai_auto"))
    candidate = make_plan(metric=PlanMetric(primary="accuracy"), trial_budget="deep")

    assert validate_plan_constraints(candidate, constraints).valid is True


def test_expert_missing_fields_rejects_planner_autofill() -> None:
    constraints = resolve_experiment_constraints(make_draft(), ExperimentControl(mode="expert"))

    result = validate_plan_constraints(make_plan(), constraints)

    missing = [item for item in result.violations if item.code == "MISSING_REQUIRED_EXPERT_CONFIGURATION"]
    assert result.valid is False
    assert {item.field for item in missing} == {"metric", "validation", "model_selection", "search_budget"}


def test_missing_candidate_model_selection_is_reported() -> None:
    constraints = resolve_experiment_constraints(make_draft(), ExperimentControl(mode="ai_auto"))

    result = validate_plan_constraints(make_plan(models=PlanModels()), constraints)

    assert any(item.code == "MISSING_REQUIRED_PLAN_FIELD" and item.field == "model_selection" for item in result.violations)


def test_missing_serialized_constraint_metadata_is_reported() -> None:
    constraints = _fully_locked_constraints()
    payload = constraints.model_dump()
    del payload["fields"]["metric"]
    restored = ResolvedExperimentConstraints.model_validate(payload)

    result = validate_plan_constraints(make_plan(), restored)

    assert any(item.code == "CONSTRAINT_METADATA_MISSING" and item.field == "metric" for item in result.violations)
