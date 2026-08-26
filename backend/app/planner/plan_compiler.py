from typing import Any, Optional

from pydantic import BaseModel

from app.automl.config_schema import (
    DataBlock,
    DatasetBlock,
    ExperimentBlock,
    ExperimentConfig,
    MetricBlock,
    ModelBlock,
    ProvenanceBlock,
    ResourceConstraintsBlock,
    SearchSpaceBlock,
    TaskBlock,
    ValidationBlock,
)
from app.automl.model_registry import UnsupportedModelError, get_model_spec
from app.planner.schemas import (
    CompileFeedback,
    CompileModelRef,
    ExperimentPlan,
    FilteredModel,
    ValidationAdjustment,
    ValidationResult,
)


class PlanCompilationError(ValueError):
    pass


class CompileResult(BaseModel):
    config: ExperimentConfig
    feedback: CompileFeedback


METRIC_DIRECTIONS = {
    "f1": "maximize",
    "macro_f1": "maximize",
    "balanced_accuracy": "maximize",
    "accuracy": "maximize",
    "roc_auc": "maximize",
    "r2": "maximize",
    "rmse": "minimize",
    "mae": "minimize",
}

SEARCH_SPACE_SIZE_BY_BUDGET = {
    "quick": "small",
    "standard": "medium",
}

ENGINE_VALIDATION_STRATEGY_BY_TASK = {
    "classification": {"stratified_k_fold", "group_k_fold", "leave_one_group_out"},
    "regression": {"k_fold", "group_k_fold", "leave_one_group_out"},
}


def compile_plan(plan: ExperimentPlan, validation: ValidationResult) -> CompileResult:
    if not validation.summary.can_compile:
        raise PlanCompilationError("ExperimentPlan cannot be compiled because validation failed.")
    if plan.trial_budget == "deep":
        raise PlanCompilationError("Deep search budget is not executable in P1.6; choose Quick or Standard.")
    if plan.resource_constraints.ram_limit_enabled:
        raise PlanCompilationError("Device runtime RAM hard limits are not executable in P1.6.")

    search_space_size = SEARCH_SPACE_SIZE_BY_BUDGET[plan.trial_budget]
    executable_models = [model for model in plan.models.included if _model_exclusion(plan, model.id) is None]
    if not executable_models:
        raise PlanCompilationError(f"No executable models remain after compiler filtering for task: {plan.task.task_type}.")

    validation_strategy = _engine_validation_strategy(plan)
    validation_group_column = plan.validation.group_column if validation_strategy in {"group_k_fold", "leave_one_group_out"} else None
    feedback = _build_compile_feedback(plan, executable_models, validation_strategy, validation_group_column)

    config = ExperimentConfig(
        experiment=ExperimentBlock(
            name=plan.experiment_name,
            dataset_id=plan.dataset_id,
        ),
        dataset=DatasetBlock(
            filename=plan.filename,
            source_path=plan.source_path,
            rows=plan.rows,
            columns=plan.columns,
        ),
        data=DataBlock(
            target=plan.target_column,
            features=plan.feature_columns,
            group=plan.group_column,
        ),
        task=TaskBlock(
            type=plan.task.task_type,
            subtype=plan.task.subtype,
            positive_label=plan.task.positive_label,
        ),
        metric=MetricBlock(
            primary=plan.metric.primary,
            direction=_metric_direction(plan.metric.primary),
        ),
        validation=ValidationBlock(
            strategy=validation_strategy,
            group_column=validation_group_column,
            n_splits=plan.validation.folds,
            shuffle=False,
        ),
        models=[
            ModelBlock(
                id=model.id,
                enabled=True,
                search_space=search_space_size,
                parameter_search_space=model.parameter_search_space,
                trial_quota=model.trial_quota,
                class_weight_policy=model.class_weight_policy,
                decision_threshold=model.decision_threshold,
                threshold_target_label=model.threshold_target_label,
            )
            for model in executable_models
        ],
        search_space=SearchSpaceBlock(
            budget=plan.trial_budget,
            size=search_space_size,
        ),
        resource_constraints=ResourceConstraintsBlock(
            flash_limit_enabled=plan.resource_constraints.flash_limit_enabled,
            flash_limit_kb=plan.resource_constraints.flash_limit_kb,
            ram_limit_enabled=plan.resource_constraints.ram_limit_enabled,
            ram_limit_kb=plan.resource_constraints.ram_limit_kb,
        ),
        provenance=ProvenanceBlock(
            planner_source=plan.planner_source,
            experiment_plan_schema_version=plan.schema_version,
            validation_status=validation.status,
        ),
        compiler=feedback.model_dump(),
    )
    return CompileResult(config=config, feedback=feedback)


def render_experiment_yaml(config: ExperimentConfig) -> str:
    return _render_yaml_value(config.model_dump(exclude_none=False))


def _engine_validation_strategy(plan: ExperimentPlan) -> str:
    supported = ENGINE_VALIDATION_STRATEGY_BY_TASK[plan.task.task_type]
    if plan.validation.strategy not in supported:
        raise PlanCompilationError(
            f"当前执行引擎不支持{plan.task.task_type}任务的验证策略：{plan.validation.strategy}。"
        )
    if plan.validation.strategy in {"group_k_fold", "leave_one_group_out"} and not plan.validation.group_column:
        if plan.validation.strategy == "leave_one_group_out":
            raise PlanCompilationError("Leave-One-Group-Out 需要选择 Group / Subject 字段。")
        raise PlanCompilationError("分组五折交叉验证需要有效的分组字段，当前方案未提供。")
    return plan.validation.strategy


def _build_compile_feedback(
    plan: ExperimentPlan,
    executable_models: list[Any],
    validation_strategy: str,
    validation_group_column: Optional[str],
) -> CompileFeedback:
    executable_ids = {model.id for model in executable_models}
    recommended_models = [
        CompileModelRef(id=model.id, display_name=model.display_name)
        for model in plan.models.included
    ]
    executed_models = [
        CompileModelRef(id=model.id, display_name=model.display_name)
        for model in executable_models
    ]
    filtered_models = []
    for model in plan.models.included:
        if model.id in executable_ids:
            continue
        reason_code, reason = _model_exclusion(plan, model.id) or ("unsupported_by_engine", "当前执行引擎不支持该模型。")
        filtered_models.append(FilteredModel(
            id=model.id, display_name=model.display_name, reason_code=reason_code,
            reason=reason, severity="warning", planner_recommended=True,
        ))

    validation_adjustments: list[ValidationAdjustment] = []
    if plan.validation.strategy != validation_strategy:
        validation_adjustments.append(
            ValidationAdjustment(
                field="validation.strategy",
                original_value=plan.validation.strategy,
                compiled_value=validation_strategy,
                reason_code="engine_mvp_limitation",
                reason=(
                    f"Planner selected {plan.validation.strategy}, but the current Engine MVP "
                    f"uses {validation_strategy} for {plan.task.task_type} tasks."
                ),
            )
        )

    original_group_column = plan.validation.group_column
    if original_group_column != validation_group_column:
        validation_adjustments.append(
            ValidationAdjustment(
                field="validation.group_column",
                original_value=original_group_column,
                compiled_value=validation_group_column,
                reason_code="engine_mvp_limitation",
                reason="Compiled validation does not use a group column in the current Engine MVP.",
            )
        )

    return CompileFeedback(
        recommended_models=recommended_models,
        executed_models=executed_models,
        filtered_models=filtered_models,
        validation_adjustments=validation_adjustments,
    )


def _model_exclusion(plan: ExperimentPlan, model_id: str):
    try:
        spec = get_model_spec(model_id, plan.task.task_type)
    except UnsupportedModelError:
        return "unsupported_for_task", "模型未在当前任务类型的统一Model Registry中注册。"
    if not spec.available:
        return "dependency_missing", spec.excluded_reason or "模型依赖缺失。"
    if spec.family == "kernel" and plan.rows > 10000:
        return "resource_guard", "数据超过10000行，核方法触发训练成本保护。"
    # Preflight size classes are estimates only. Flash is measured from the
    # serialized trained model by the Engine and must not block Baseline.
    if False and plan.resource_constraints.flash_limit_enabled and plan.resource_constraints.flash_limit_kb is not None:
        conservative_minimum_kb = {"small": 32, "medium": 256, "large": 1024}.get(spec.deployment_size_estimate)
        if conservative_minimum_kb and plan.resource_constraints.flash_limit_kb < conservative_minimum_kb:
            return "resource_guard", (
                f"模型 Flash 体积等级为{spec.deployment_size_estimate}，当前{plan.resource_constraints.flash_limit_kb} KB上限"
                f"低于保守预估下限{conservative_minimum_kb} KB。"
            )
    return None


def _metric_direction(metric: str) -> str:
    return METRIC_DIRECTIONS.get(metric, "maximize")


def _render_yaml_value(value: Any, indent: int = 0) -> str:
    if isinstance(value, dict):
        lines: list[str] = []
        for key, item in value.items():
            prefix = " " * indent + f"{key}:"
            if isinstance(item, (dict, list)):
                lines.append(prefix)
                lines.append(_render_yaml_value(item, indent + 2).rstrip())
            else:
                lines.append(f"{prefix} {_format_scalar(item)}")
        return "\n".join(lines) + "\n"

    if isinstance(value, list):
        if not value:
            return " " * indent + "[]\n"
        lines = []
        for item in value:
            prefix = " " * indent + "-"
            if isinstance(item, dict):
                lines.append(prefix)
                lines.append(_render_yaml_value(item, indent + 2).rstrip())
            elif isinstance(item, list):
                lines.append(prefix)
                lines.append(_render_yaml_value(item, indent + 2).rstrip())
            else:
                lines.append(f"{prefix} {_format_scalar(item)}")
        return "\n".join(lines) + "\n"

    return " " * indent + _format_scalar(value) + "\n"


def _format_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'
