from app.planner.control_adapter import prepare_planner_constraints, review_candidate_plan
from app.planner.rule_based_planner import generate_plan
from app.planner.schemas import PlanMetric, PlannerInput
from app.schemas.p1 import ExperimentControl, FieldConstraint
from tests.planner.factories import make_dataset, make_draft


def test_old_planner_request_and_output_remain_unchanged() -> None:
    draft = make_draft()

    plan = generate_plan(PlannerInput(dataset_summary=make_dataset(), draft=draft))

    assert plan.metric.primary == "f1"
    assert plan.validation.strategy == "stratified_k_fold"
    assert plan.trial_budget == "quick"
    assert [model.id for model in plan.models.included] == ["logistic_regression", "random_forest", "svm"]
    assert "control" not in plan.model_dump()


def test_ai_auto_allows_planner_to_choose_all_unlocked_fields() -> None:
    draft = make_draft()
    constraints = prepare_planner_constraints(draft, ExperimentControl(mode="ai_auto"))
    candidate = generate_plan(PlannerInput(dataset_summary=make_dataset(), draft=draft))

    review = review_candidate_plan(candidate, constraints)

    assert review.validation.valid is True
    assert all(not item.locked for item in review.constraints.fields.values())


def test_ai_auto_rejects_change_to_explicitly_locked_metric_only() -> None:
    draft = make_draft(metric="f1")
    constraints = prepare_planner_constraints(
        draft,
        ExperimentControl(
            mode="ai_auto",
            metric_constraint=FieldConstraint(source="user", locked=True),
        ),
    )
    candidate = generate_plan(PlannerInput(dataset_summary=make_dataset(), draft=draft)).model_copy(
        update={"metric": PlanMetric(primary="accuracy")}
    )

    review = review_candidate_plan(candidate, constraints)

    assert review.validation.valid is False
    assert review.validation.violations[0].code == "LOCKED_METRIC_CHANGED"


def test_expert_with_all_explicit_values_accepts_an_unchanged_plan() -> None:
    draft = make_draft(
        metric="f1",
        validation_strategy="stratified_k_fold",
        selection_mode="manual",
        selected_models=["logistic_regression", "random_forest"],
        trial_budget="standard",
    )
    control = ExperimentControl(
        mode="expert",
        metric_constraint=FieldConstraint(source="user"),
        validation_constraint=FieldConstraint(source="user"),
        model_constraint=FieldConstraint(source="user"),
        search_constraint=FieldConstraint(source="user"),
    )
    constraints = prepare_planner_constraints(draft, control)
    candidate = generate_plan(PlannerInput(dataset_summary=make_dataset(), draft=draft))

    review = review_candidate_plan(candidate, constraints)

    assert review.validation.valid is True
    assert all(item.locked for item in review.constraints.fields.values())


def test_selection_mode_remains_separate_from_control_mode() -> None:
    draft = make_draft(selection_mode="manual", selected_models=["random_forest"])
    constraints = prepare_planner_constraints(draft, ExperimentControl(mode="ai_auto"))

    assert draft.selection_mode == "manual"
    assert constraints.mode == "ai_auto"
    assert constraints.fields["model_selection"].locked is False
