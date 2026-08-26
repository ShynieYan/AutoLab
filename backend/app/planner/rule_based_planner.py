from typing import Optional

from app.planner.schemas import (
    ExcludedModel,
    ExperimentPlan,
    PlanMetric,
    PlanModel,
    PlanModels,
    PlanReason,
    ResourceConstraints,
    PlanTask,
    PlanValidation,
    PlannerInput,
)
from app.schemas.p0 import ColumnSummary, DatasetSummary, ExperimentDraft, PlannerWarning
from app.automl.model_registry import get_model_spec, list_model_specs


SVM_ROW_THRESHOLD = 10000


def generate_plan(planner_input: PlannerInput) -> ExperimentPlan:
    dataset = planner_input.dataset_summary
    draft = planner_input.draft
    target_summary = _find_column(dataset, draft.target_column)
    group_summary = _find_column(dataset, draft.group_column) if draft.group_column else None

    task = _resolve_task(dataset, target_summary, draft.task_type_override)
    if task.task_type == "classification" and task.subtype == "binary":
        task = task.model_copy(update={"positive_label": draft.positive_label})
    metric = _recommend_metric(draft, task)
    validation = _recommend_validation(draft, task, group_summary)
    feature_columns = _resolve_feature_columns(dataset, draft)
    models, warnings = _recommend_models(dataset, draft, task)

    reasons = [
        PlanReason(code="rule_based_planner", message="Plan generated from DatasetSummary and ExperimentDraft."),
        PlanReason(code="dataset_shape", message=f"Dataset has {dataset.rows} rows and {dataset.columns} columns."),
    ]

    plan_without_yaml = ExperimentPlan(
        experiment_name=draft.experiment_name,
        dataset_id=draft.dataset_id,
        filename=dataset.filename,
        source_path=dataset.source_path,
        rows=dataset.rows,
        columns=dataset.columns,
        trial_budget=draft.trial_budget,
        target_column=draft.target_column,
        feature_columns=feature_columns,
        group_column=draft.group_column,
        task=task,
        metric=metric,
        validation=validation,
        models=models,
        resource_constraints=ResourceConstraints(
            flash_limit_enabled=draft.flash_limit_enabled,
            flash_limit_kb=draft.flash_limit_kb if draft.flash_limit_enabled else None,
            ram_limit_enabled=draft.ram_limit_enabled,
            ram_limit_kb=draft.ram_limit_kb if draft.ram_limit_enabled else None,
        ),
        warnings=warnings,
        reasons=reasons,
        yaml_preview="",
    )
    yaml_preview = render_experiment_plan_yaml(plan_without_yaml)
    return plan_without_yaml.model_copy(update={"yaml_preview": yaml_preview})


def _find_column(dataset: DatasetSummary, column_name: Optional[str]) -> Optional[ColumnSummary]:
    if not column_name:
        return None
    for column in dataset.column_summaries:
        if column.name == column_name:
            return column
    return None


def _infer_task(dataset: DatasetSummary, target: Optional[ColumnSummary]) -> PlanTask:
    if target is None:
        return PlanTask(
            task_type="classification",
            subtype="unknown",
            reasons=[PlanReason(code="target_missing", message="Target column was not found; defaulted to classification for preview.")],
        )

    dtype = target.dtype.lower()
    unique_ratio = target.unique_count / dataset.rows if dataset.rows else 0
    classification_dtypes = {"string", "category", "bool", "object"}

    if dtype in classification_dtypes or (dtype == "int" and target.unique_count <= max(10, int(dataset.rows * 0.2))):
        subtype = "binary" if target.unique_count == 2 else "multiclass"
        return PlanTask(
            task_type="classification",
            subtype=subtype,
            reasons=[
                PlanReason(code="target_dtype", message=f"Target dtype is {target.dtype}."),
                PlanReason(code="target_unique_count", message=f"Target has {target.unique_count} unique values."),
            ],
        )

    return PlanTask(
        task_type="regression",
        subtype=None,
        reasons=[
            PlanReason(code="target_numeric", message=f"Target dtype is {target.dtype}."),
            PlanReason(code="target_unique_ratio", message=f"Target unique ratio is {unique_ratio:.3f}."),
        ],
    )


def _resolve_task(
    dataset: DatasetSummary,
    target: Optional[ColumnSummary],
    override: Optional[str],
) -> PlanTask:
    inferred = _infer_task(dataset, target)
    if not override:
        return inferred
    mapping = {
        "binary_classification": ("classification", "binary"),
        "multiclass_classification": ("classification", "multiclass"),
        "regression": ("regression", None),
    }
    task_type, subtype = mapping[override]
    return PlanTask(
        task_type=task_type,
        subtype=subtype,
        reasons=[PlanReason(code="user_task_type", message=f"User selected task type {override}.")],
    )


def _recommend_metric(draft: ExperimentDraft, task: PlanTask) -> PlanMetric:
    if draft.metric and draft.metric != "auto":
        return PlanMetric(
            primary=draft.metric,
            reasons=[PlanReason(code="user_selected_metric", message=f"User selected metric {draft.metric}.")],
        )

    if task.task_type == "regression":
        return PlanMetric(primary="rmse", reasons=[PlanReason(code="regression_default", message="Regression task uses RMSE by default.")])

    if task.subtype == "binary":
        return PlanMetric(primary="f1", reasons=[PlanReason(code="binary_classification_default", message="Binary classification uses F1 by default.")])

    return PlanMetric(primary="macro_f1", reasons=[PlanReason(code="multiclass_default", message="Multiclass classification uses Macro F1 by default.")])


def _recommend_validation(draft: ExperimentDraft, task: PlanTask, group: Optional[ColumnSummary]) -> PlanValidation:
    if draft.validation_strategy and draft.validation_strategy != "auto":
        return PlanValidation(
            strategy=draft.validation_strategy,
            group_column=draft.group_column,
            folds=None if draft.validation_strategy == "leave_one_group_out" else 5,
            reasons=[PlanReason(code="user_selected_validation", message=f"User selected validation strategy {draft.validation_strategy}.")],
        )

    if group is not None:
        if group.unique_count >= 5:
            return PlanValidation(
                strategy="group_k_fold",
                group_column=group.name,
                folds=5,
                reasons=[PlanReason(code="group_five_fold", message=f"Group column has {group.unique_count} unique groups and supports five-fold validation.")],
            )
        return PlanValidation(
            strategy="leave_one_group_out",
            group_column=group.name,
            folds=None,
            reasons=[PlanReason(code="group_available", message=f"Group column {group.name} is available.")],
        )

    if task.task_type == "classification":
        return PlanValidation(
            strategy="stratified_k_fold",
            folds=5,
            reasons=[PlanReason(code="classification_no_group", message="No group column; classification uses Stratified K-Fold.")],
        )

    return PlanValidation(
        strategy="k_fold",
        folds=5,
        reasons=[PlanReason(code="regression_no_group", message="No group column; regression uses K-Fold.")],
    )


def _resolve_feature_columns(dataset: DatasetSummary, draft: ExperimentDraft) -> list[str]:
    excluded = {draft.target_column}
    if draft.group_column:
        excluded.add(draft.group_column)

    if draft.feature_mode == "manual":
        return [column for column in draft.feature_columns if column not in excluded]

    return [column.name for column in dataset.column_summaries if column.name not in excluded]


def _recommend_models(dataset: DatasetSummary, draft: ExperimentDraft, task: PlanTask) -> tuple[PlanModels, list[PlannerWarning]]:
    task_type = task.task_type
    if draft.selection_mode == "manual" and draft.selected_models:
        candidate_ids = [_normalize_model_id(model) for model in draft.selected_models]
    elif task_type == "classification":
        candidate_ids = (
            ["logistic_regression", "random_forest", "svm"]
            if dataset.rows <= 2000 else
            ["logistic_regression", "decision_tree_classifier", "random_forest", "gradient_boosting_classifier", "xgboost_classifier"]
        )
    else:
        candidate_ids = (
            ["ridge", "random_forest_regressor", "svr"]
            if dataset.rows <= 2000 else
            ["linear_regression", "ridge", "random_forest_regressor", "gradient_boosting_regressor", "xgboost_regressor"]
        )

    included: list[PlanModel] = []
    excluded: list[ExcludedModel] = []
    warnings: list[PlannerWarning] = []

    for model_id in candidate_ids:
        try:
            spec = get_model_spec(model_id, task_type)
        except Exception:
            excluded.append(ExcludedModel(
                id=model_id, display_name=model_id, reason_code="model_not_registered",
                reason=f"模型 {model_id} 未在统一Model Registry中注册。", severity="error",
            ))
            continue
        display_name = spec.display_name_cn
        if not spec.available:
            excluded.append(ExcludedModel(
                id=model_id, display_name=display_name, reason_code="dependency_missing",
                reason=spec.excluded_reason or "模型依赖不可用。",
            ))
            continue
        is_protected = spec.family == "kernel"
        if dataset.rows > SVM_ROW_THRESHOLD and is_protected and draft.selection_mode != "manual":
            excluded.append(
                ExcludedModel(
                    id=model_id,
                    display_name=display_name,
                    reason_code="dataset_too_large",
                    reason=f"数据量超过 {SVM_ROW_THRESHOLD} 行，核方法训练成本过高。",
                )
            )
            warnings.append(
                PlannerWarning(
                    level="warning",
                    code="svm_excluded_large_dataset",
                    message=f"{display_name}因数据量较大被排除。",
                )
            )
            continue

        if dataset.rows > SVM_ROW_THRESHOLD and is_protected and draft.selection_mode == "manual":
            warnings.append(
                PlannerWarning(
                    level="warning",
                    code="manual_svm_large_dataset",
                    message=f"用户指定了{display_name}，但当前数据量可能导致训练时间较长。",
                )
            )

        included.append(
            PlanModel(
                id=model_id,
                display_name=display_name,
                reasons=[PlanReason(code="registry_recommendation", message=f"根据数据规模与任务类型，从统一Model Registry选择{display_name}。")],
            )
        )

    return PlanModels(included=included, excluded=excluded), warnings


def _normalize_model_id(model: str) -> str:
    return model.strip().lower().replace(" ", "_").replace("-", "_")


def render_experiment_plan_yaml(plan: ExperimentPlan) -> str:
    lines = [
        'schema_version: "0.1"',
        "planner:",
        "  source: rule_based",
        "experiment:",
        f"  name: {_yaml_scalar(plan.experiment_name)}",
        f"  dataset_id: {_yaml_scalar(plan.dataset_id)}",
        f"  filename: {_yaml_scalar(plan.filename)}",
        f"  rows: {plan.rows}",
        f"  columns: {plan.columns}",
        "data:",
        f"  target_column: {_yaml_scalar(plan.target_column)}",
        "  feature_columns:",
    ]
    lines.extend([f"    - {_yaml_scalar(column)}" for column in plan.feature_columns] or ["    []"])
    lines.extend(
        [
            f"  group_column: {_yaml_scalar(plan.group_column) if plan.group_column else 'null'}",
            "task:",
            f"  type: {plan.task.task_type}",
            f"  subtype: {_yaml_scalar(plan.task.subtype) if plan.task.subtype else 'null'}",
            f"  positive_label: {_yaml_scalar(plan.task.positive_label) if plan.task.positive_label is not None else 'null'}",
            "metric:",
            f"  primary: {plan.metric.primary}",
            "validation:",
            f"  strategy: {plan.validation.strategy}",
            f"  group_column: {_yaml_scalar(plan.validation.group_column) if plan.validation.group_column else 'null'}",
            f"  folds: {plan.validation.folds if plan.validation.folds is not None else 'null'}",
            "models:",
            "  included:",
        ]
    )
    for model in plan.models.included:
        lines.extend(
            [
                f"    - id: {model.id}",
                f"      display_name: {_yaml_scalar(model.display_name)}",
            ]
        )
    if not plan.models.included:
        lines.append("    []")
    lines.append("  excluded:")
    for model in plan.models.excluded:
        lines.extend(
            [
                f"    - id: {model.id}",
                f"      reason_code: {model.reason_code}",
                f"      reason: {_yaml_scalar(model.reason)}",
                f"      severity: {model.severity}",
            ]
        )
    if not plan.models.excluded:
        lines.append("    []")
    lines.extend(
        [
            "resource_constraints:",
            f"  flash_limit_enabled: {_yaml_bool(plan.resource_constraints.flash_limit_enabled)}",
            f"  flash_limit_kb: {plan.resource_constraints.flash_limit_kb if plan.resource_constraints.flash_limit_kb is not None else 'null'}",
            f"  ram_limit_enabled: {_yaml_bool(plan.resource_constraints.ram_limit_enabled)}",
            f"  ram_limit_kb: {plan.resource_constraints.ram_limit_kb if plan.resource_constraints.ram_limit_kb is not None else 'null'}",
        ]
    )
    lines.append("warnings:")
    for warning in plan.warnings:
        lines.extend(
            [
                f"  - level: {warning.level}",
                f"    code: {warning.code}",
                f"    message: {_yaml_scalar(warning.message)}",
            ]
        )
    if not plan.warnings:
        lines.append("  []")
    lines.append("reasons:")
    for reason in plan.reasons:
        lines.extend(
            [
                f"  - code: {reason.code}",
                f"    message: {_yaml_scalar(reason.message)}",
            ]
        )
    return "\n".join(lines) + "\n"


def _yaml_scalar(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _yaml_bool(value: bool) -> str:
    return "true" if value else "false"
