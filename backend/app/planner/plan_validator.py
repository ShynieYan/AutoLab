from app.planner.schemas import ExperimentPlan, ValidationIssue, ValidationResult, ValidationSummary
from app.automl.parameter_space import validate_parameter_space
from app.agent.class_imbalance import supports_class_weight, supports_threshold_tuning


SUPPORTED_TASK_TYPES = {"classification", "regression"}
SUPPORTED_VALIDATION_STRATEGIES = {
    "leave_one_group_out",
    "group_k_fold",
    "stratified_k_fold",
    "k_fold",
}
GROUP_REQUIRED_VALIDATION_STRATEGIES = {"leave_one_group_out", "group_k_fold"}


def validate_plan(plan: ExperimentPlan) -> ValidationResult:
    hard_errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    if plan.trial_budget == "deep":
        hard_errors.append(
            ValidationIssue(
                level="error",
                code="deep_budget_unsupported",
                message="Deep search budget is not supported by the P1.6 execution engine; choose Quick or Standard.",
                path="trial_budget",
            )
        )

    if plan.resource_constraints.ram_limit_enabled:
        hard_errors.append(
            ValidationIssue(
                level="error",
                code="deployment_ram_limit_unsupported",
                message="Device runtime RAM cannot be measured accurately in P1.6; an enabled RAM hard limit cannot be executed.",
                path="resource_constraints.ram_limit_enabled",
            )
        )

    if plan.resource_constraints.flash_limit_enabled and not plan.resource_constraints.flash_limit_kb:
        hard_errors.append(
            ValidationIssue(
                level="error",
                code="flash_limit_missing",
                message="Flash limit must be a positive KB value when enabled.",
                path="resource_constraints.flash_limit_kb",
            )
        )

    target_column = plan.target_column.strip() if plan.target_column else ""
    group_column = plan.group_column.strip() if plan.group_column else None

    if not target_column:
        hard_errors.append(
            ValidationIssue(
                level="error",
                code="target_missing",
                message="Target column is required.",
                path="target_column",
            )
        )

    if not plan.feature_columns:
        hard_errors.append(
            ValidationIssue(
                level="error",
                code="features_empty",
                message="At least one feature column is required.",
                path="feature_columns",
            )
        )

    if not plan.models.included:
        hard_errors.append(
            ValidationIssue(
                level="error",
                code="models_empty",
                message="At least one included model is required.",
                path="models.included",
            )
        )

    for model in plan.models.included:
        if model.class_weight_policy is not None and (plan.task.task_type != "classification" or not supports_class_weight(model.id)):
            hard_errors.append(ValidationIssue(
                level="error", code="class_weight_policy_unsupported",
                message="当前模型不支持类别权重自动调整。",
                path=f"models.{model.id}.class_weight_policy",
            ))
        if model.decision_threshold is not None and (plan.task.task_type != "classification" or not supports_threshold_tuning(model.id) or not model.threshold_target_label):
            hard_errors.append(ValidationIssue(
                level="error", code="decision_threshold_unsupported",
                message="当前模型不支持基于 OOF 证据的阈值自动调整。",
                path=f"models.{model.id}.decision_threshold",
            ))
        if model.trial_quota is not None and model.trial_quota < 0:
            hard_errors.append(ValidationIssue(
                level="error", code="model_trial_quota_invalid",
                message="Model trial quota must be between 0 and 100.",
                path=f"models.{model.id}.trial_quota",
            ))
        if model.parameter_search_space is None:
            continue
        try:
            validate_parameter_space(model.id, model.parameter_search_space)
        except ValueError as exc:
            hard_errors.append(ValidationIssue(
                level="error", code="model_parameter_space_invalid", message=str(exc),
                path=f"models.{model.id}.parameter_search_space",
            ))

    allocated_total = sum(model.trial_quota or 0 for model in plan.models.included)
    if allocated_total > 100:
        hard_errors.append(ValidationIssue(
            level="error", code="model_trial_quota_total_exceeded",
            message="Total model trial quota cannot exceed 100.", path="models.included",
        ))

    task_type = str(plan.task.task_type)
    if task_type not in SUPPORTED_TASK_TYPES:
        hard_errors.append(
            ValidationIssue(
                level="error",
                code="unsupported_task_type",
                message=f"Unsupported task type: {task_type}.",
                path="task.task_type",
            )
        )

    validation_strategy = plan.validation.strategy
    if validation_strategy not in SUPPORTED_VALIDATION_STRATEGIES:
        hard_errors.append(
            ValidationIssue(
                level="error",
                code="validation_invalid",
                message=f"Unsupported validation strategy: {validation_strategy}.",
                path="validation.strategy",
            )
        )

    expected_non_group = "stratified_k_fold" if task_type == "classification" else "k_fold"
    if validation_strategy in {"stratified_k_fold", "k_fold"} and validation_strategy != expected_non_group:
        hard_errors.append(ValidationIssue(
            level="error", code="validation_task_mismatch",
            message=f"Validation strategy {validation_strategy} is not supported for {task_type} tasks.",
            path="validation.strategy",
        ))

    validation_group_column = plan.validation.group_column.strip() if plan.validation.group_column else None
    effective_group_column = validation_group_column or group_column
    if validation_strategy in GROUP_REQUIRED_VALIDATION_STRATEGIES and not effective_group_column:
        hard_errors.append(
            ValidationIssue(
                level="error",
                code="group_required_missing",
                message=f"Validation strategy {validation_strategy} requires a group column.",
                path="validation.group_column",
            )
        )
    if validation_strategy in {"stratified_k_fold", "k_fold", "group_k_fold"} and plan.validation.folds != 5:
        hard_errors.append(ValidationIssue(
            level="error", code="validation_fold_count_invalid",
            message="当前版本的 K-Fold 验证固定为 5 折。",
            path="validation.folds",
        ))

    if group_column and target_column and group_column == target_column:
        hard_errors.append(
            ValidationIssue(
                level="error",
                code="group_equals_target",
                message="Group column cannot be the same as target column.",
                path="group_column",
            )
        )

    status = "failed" if hard_errors else "warning" if warnings else "pass"
    return ValidationResult(
        status=status,
        hard_errors=hard_errors,
        warnings=warnings,
        summary=ValidationSummary(
            can_compile=not hard_errors,
            error_count=len(hard_errors),
            warning_count=len(warnings),
        ),
    )
