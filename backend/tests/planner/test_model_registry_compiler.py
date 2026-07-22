from app.planner.plan_compiler import compile_plan
from app.planner.schemas import PlanModel, PlanModels, ResourceConstraints, ValidationResult, ValidationSummary
from tests.planner.factories import make_plan


def test_compiler_treats_preflight_flash_size_as_non_blocking_estimate() -> None:
    plan = make_plan(
        models=PlanModels(included=[
            PlanModel(id="logistic_regression", display_name="逻辑回归分类器"),
            PlanModel(id="random_forest", display_name="随机森林分类器"),
        ]),
        resource_constraints=ResourceConstraints(flash_limit_enabled=True, flash_limit_kb=64),
    )
    validation = ValidationResult(status="pass", summary=ValidationSummary(can_compile=True, error_count=0, warning_count=0))

    compiled = compile_plan(plan, validation)

    assert [item.id for item in compiled.feedback.executed_models] == ["logistic_regression", "random_forest"]
    assert compiled.feedback.filtered_models == []
    assert [item.id for item in compiled.config.models] == ["logistic_regression", "random_forest"]
