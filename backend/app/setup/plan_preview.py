from typing import Any, Optional

from app.planner.constraint_validator import ConstraintViolation
from app.planner.control_adapter import prepare_planner_constraints, review_candidate_plan
from app.planner.rule_based_planner import generate_plan, render_experiment_plan_yaml
from app.planner.schemas import ExcludedModel, PlanReason, PlannerInput
from app.schemas.p0 import DatasetSummary, ExperimentDraft, PlannerWarning
from app.schemas.p1 import ExperimentControl, FieldConstraint
from app.setup.rule_review import build_ai_review
from app.setup.schemas import (
    AIReview,
    DecisionField,
    FieldDecision,
    PlanPreviewIssue,
    PlanPreviewV2,
    PlanPreviewV2Request,
)


class SetupV2ValidationError(ValueError):
    def __init__(self, message: str, fields: Optional[list[str]] = None):
        super().__init__(message)
        self.fields = fields or []


def build_plan_preview_v2(
    summary: DatasetSummary,
    request: PlanPreviewV2Request,
) -> PlanPreviewV2:
    if request.dataset_id != summary.dataset_id or request.review.dataset_id != summary.dataset_id:
        raise SetupV2ValidationError("数据分析结果与当前数据集不一致，请重新执行数据分析。")
    authoritative_review = build_ai_review(summary)
    if request.review.model_dump(exclude={"reviewed_at"}) != authoritative_review.model_dump(exclude={"reviewed_at"}):
        raise SetupV2ValidationError("数据分析结果已过期或被修改，请重新执行数据分析。")

    target_decision = request.field_decisions.get("target")
    if target_decision is None or target_decision.source != "user" or not target_decision.value:
        raise SetupV2ValidationError("生成实验方案前必须由用户确认目标列。", ["target"])
    target = str(target_decision.value)
    column_names = {column.name for column in summary.column_summaries}
    if target not in column_names:
        raise SetupV2ValidationError("用户确认的目标列不在当前数据集中。", ["target"])
    task_override = _task_override(request.field_decisions.get("task_type"))
    _validate_task_override(summary, target, task_override)
    requires_group_confirmation = any(
        question.question_code == "CONFIRM_GROUP" for question in authoritative_review.questions
    )
    if requires_group_confirmation and not _is_user_decision(request.field_decisions.get("group")):
        raise SetupV2ValidationError(
            "检测到疑似分组字段，请确认分组字段或明确选择不使用分组字段。",
            ["group"],
        )
    effective_review_task = task_override or _task_type_for_target(summary, target)
    requires_positive_confirmation = effective_review_task == "binary_classification"
    if requires_positive_confirmation and not _is_user_decision(request.field_decisions.get("positive_class")):
        raise SetupV2ValidationError("二分类任务需要确认正类。", ["positive_class"])
    if requires_positive_confirmation:
        positive_value = request.field_decisions["positive_class"].value
        positive_options = _target_values(summary, target)
        if not any(str(option) == str(positive_value) for option in positive_options):
            raise SetupV2ValidationError("选择的正类不在目标标签中。", ["positive_class"])

    if request.control.mode == "expert":
        missing = [
            field for field in ("metric", "validation", "models", "search_budget")
            if not _is_user_decision(request.field_decisions.get(field))
        ]
        if missing:
            raise SetupV2ValidationError("专家模式缺少必需的用户配置，规则引擎不会自动补齐。", missing)

    draft = _build_draft(summary, request, target)
    effective_control = _effective_control(request.control, request.field_decisions)
    constraints = prepare_planner_constraints(draft, effective_control)
    plan = generate_plan(PlannerInput(dataset_summary=summary, draft=draft))
    plan = _localize_plan(plan, authoritative_review, task_override)
    controlled_review = review_candidate_plan(plan, constraints)
    decisions = _build_output_decisions(summary, request, plan, controlled_review.constraints.fields)
    issues = [_localized_issue(item) for item in controlled_review.validation.violations]

    return PlanPreviewV2(
        dataset_id=summary.dataset_id,
        control_mode=request.control.mode,
        task_type=_task_decision(request, plan, authoritative_review),
        decisions=decisions,
        plan=plan,
        constraint_valid=controlled_review.validation.valid,
        issues=issues,
        risks=authoritative_review.risks,
        reproduction_of_run_id=request.reproduction_of_run_id,
    )


def resolve_preview_constraints(
    summary: DatasetSummary,
    request: PlanPreviewV2Request,
):
    """Rebuild the authoritative field constraints used by preview and confirmation."""
    target_decision = request.field_decisions.get("target")
    if target_decision is None or not target_decision.value:
        raise SetupV2ValidationError("确认方案前必须提供目标列。", ["target"])
    draft = _build_draft(summary, request, str(target_decision.value))
    return prepare_planner_constraints(
        draft,
        _effective_control(request.control, request.field_decisions),
    )


def _localize_plan(plan, review: AIReview, task_override: Optional[str] = None):
    task_reason = PlanReason(
        code="user_task_type" if task_override else "task_detection",
        message=(f"用户根据目标变量语义将任务类型明确设置为{_detailed_task_label(task_override)}。"
                 if task_override else _task_reason(review)),
    )
    metric_reason = PlanReason(code="metric_recommendation", message=_metric_reason(review, plan.metric.primary))
    validation_reason = PlanReason(
        code="validation_recommendation",
        message=_validation_reason(plan.validation.strategy, plan.group_column),
    )
    localized_models = [
        model.model_copy(update={
            "reasons": [PlanReason(
                code="model_recommendation",
                message=f"{model.display_name} 用于建立可解释基线或验证非线性关系。",
            )]
        })
        for model in plan.models.included
    ]
    localized_excluded = [
        ExcludedModel(
            id=model.id,
            display_name=model.display_name,
            reason_code=model.reason_code,
            reason=f"数据规模较大，暂不建议在当前实验中使用 {model.display_name}。",
            severity=model.severity,
        )
        for model in plan.models.excluded
    ]
    localized_warnings = [
        PlannerWarning(
            level=warning.level,
            code=warning.code,
            message="数据规模较大，部分计算成本较高的模型已从推荐范围中排除。",
        )
        for warning in plan.warnings
    ]
    localized = plan.model_copy(update={
        "task": plan.task.model_copy(update={"reasons": [task_reason]}),
        "metric": plan.metric.model_copy(update={"reasons": [metric_reason]}),
        "validation": plan.validation.model_copy(update={"reasons": [validation_reason]}),
        "models": plan.models.model_copy(update={"included": localized_models, "excluded": localized_excluded}),
        "warnings": localized_warnings,
        "reasons": [
            PlanReason(code="rule_based_design", message="实验方案由规则引擎根据数据摘要和用户约束生成。"),
            PlanReason(code="dataset_shape", message=f"当前数据集包含 {plan.rows} 条样本和 {plan.columns} 个字段。"),
        ],
        "yaml_preview": "",
    })
    return localized.model_copy(update={"yaml_preview": render_experiment_plan_yaml(localized)})


def _build_draft(summary: DatasetSummary, request: PlanPreviewV2Request, target: str) -> ExperimentDraft:
    fields = request.field_decisions
    group = _user_value(fields.get("group"), None)
    positive_class = _user_value(fields.get("positive_class"), None)
    task_type_override = _task_override(fields.get("task_type"))
    features = _user_value(fields.get("features"), [])
    metric = _canonical_metric(_user_value(fields.get("metric"), _recommended_metric(request.review, task_type_override)))
    validation = _canonical_validation(_user_value(fields.get("validation"), "auto"))
    models = _model_ids(_user_value(fields.get("models"), []))
    budget = _canonical_budget(_user_value(fields.get("search_budget"), "standard"))
    resources = _user_value(fields.get("resource_constraints"), {}) or {}

    return ExperimentDraft(
        experiment_name=request.experiment_name or f"{summary.filename.rsplit('.', 1)[0]}_规则实验",
        dataset_id=summary.dataset_id,
        target_column=target,
        task_type_override=task_type_override,
        feature_mode="manual" if features else "all_except_target",
        feature_columns=list(features) if features else [],
        group_column=str(group) if group else None,
        positive_label=str(positive_class) if positive_class is not None else None,
        metric=str(metric),
        validation_strategy=str(validation),
        trial_budget=budget,
        selection_mode="manual" if models else "agent_auto",
        selected_models=models,
        flash_limit_enabled=bool(resources.get("flash_limit_enabled", False)),
        flash_limit_kb=resources.get("flash_limit_kb"),
        ram_limit_enabled=bool(resources.get("ram_limit_enabled", False)),
        ram_limit_kb=resources.get("ram_limit_kb"),
    )


def _effective_control(
    control: ExperimentControl,
    decisions: dict[DecisionField, FieldDecision],
) -> ExperimentControl:
    mapping = {
        "metric_constraint": "metric",
        "validation_constraint": "validation",
        "model_constraint": "models",
        "search_constraint": "search_budget",
    }
    updates = {}
    for constraint_name, field in mapping.items():
        decision = decisions.get(field)
        original = getattr(control, constraint_name)
        if _is_user_decision(decision):
            updates[constraint_name] = FieldConstraint(
                source="user",
                locked=bool(original.locked or decision.locked),
            )
        else:
            updates[constraint_name] = FieldConstraint(source="default", locked=False)
    return control.model_copy(update=updates)


def _build_output_decisions(summary, request, plan, resolved_fields) -> dict[DecisionField, FieldDecision]:
    supplied = request.field_decisions
    target = supplied["target"]
    group = supplied.get("group")
    positive_class = supplied.get("positive_class")
    task_type = _task_decision(request, plan, request.review)
    features = supplied.get("features")
    resources = supplied.get("resource_constraints")
    return {
        "target": FieldDecision(
            value=plan.target_column, display_value=plan.target_column, source="user", locked=True,
            reason=target.reason or "目标列已由用户确认。",
        ),
        "task_type": task_type,
        "group": FieldDecision(
            value=plan.group_column, display_value=plan.group_column or "不使用分组字段",
            source="user" if _is_user_decision(group) else "default",
            locked=bool(_is_user_decision(group)),
            reason=group.reason if _is_user_decision(group) else "未确认分组字段，当前方案不启用分组约束。",
        ),
        "positive_class": FieldDecision(
            value=plan.task.positive_label, display_value=plan.task.positive_label or "不适用",
            source="user" if _is_user_decision(positive_class) else "default",
            locked=bool(_is_user_decision(positive_class)),
            reason=positive_class.reason if _is_user_decision(positive_class) else "当前任务不需要确认正类。",
        ),
        "features": FieldDecision(
            value=plan.feature_columns, display_value=f"{len(plan.feature_columns)} 个特征",
            source="user" if _is_user_decision(features) else "planner",
            locked=bool(_is_user_decision(features)),
            reason=features.reason if _is_user_decision(features) else "默认使用目标列和分组列之外的可用字段。",
        ),
        "metric": _controlled_decision("metric", plan.metric.primary, supplied, resolved_fields, _metric_reason(request.review, plan.metric.primary)),
        "validation": _controlled_decision("validation", plan.validation.strategy, supplied, resolved_fields, _validation_reason(plan.validation.strategy, plan.group_column)),
        "models": _controlled_decision("models", [model.id for model in plan.models.included], supplied, resolved_fields, _model_reason(summary.rows, plan.task.task_type)),
        "search_budget": _controlled_decision("search_budget", plan.trial_budget, supplied, resolved_fields, "Standard 在计算成本与搜索覆盖范围之间保持平衡，适合作为首轮正式验证。"),
        "resource_constraints": FieldDecision(
            value=plan.resource_constraints.model_dump(),
            display_value=_resource_display(plan.resource_constraints.model_dump()),
            source="user" if _is_user_decision(resources) else "default",
            locked=bool(_is_user_decision(resources)),
            reason=resources.reason if _is_user_decision(resources) else "用户未设置资源上限，采用默认资源策略。",
        ),
    }


def _controlled_decision(field, value, supplied, resolved_fields, planner_reason) -> FieldDecision:
    input_decision = supplied.get(field)
    resolved_key = "model_selection" if field == "models" else field
    resolved = resolved_fields[resolved_key]
    is_user = _is_user_decision(input_decision)
    return FieldDecision(
        value=value,
        display_value=_display_value(field, value),
        source="user" if is_user else "planner",
        locked=resolved.locked,
        reason=input_decision.reason if is_user else planner_reason,
    )


def _is_user_decision(decision: Optional[FieldDecision]) -> bool:
    return decision is not None and decision.source == "user"


def _user_value(decision: Optional[FieldDecision], fallback: Any) -> Any:
    return decision.value if _is_user_decision(decision) else fallback


def _canonical_metric(value: Any) -> str:
    aliases = {"Macro F1": "macro_f1", "F1": "f1", "RMSE": "rmse"}
    return aliases.get(str(value), str(value))


def _recommended_metric(review: AIReview, override: Optional[str] = None) -> str:
    task_type = override or review.dataset_facts.task_type
    if task_type == "regression":
        return "rmse"
    if task_type == "multiclass_classification":
        return "macro_f1"
    if any(risk.risk_code == "CLASS_IMBALANCE" for risk in review.risks):
        return "macro_f1"
    return "f1"


def _canonical_validation(value: Any) -> str:
    aliases = {
        "loso": "leave_one_group_out", "group_kfold": "group_k_fold",
        "stratified_kfold": "stratified_k_fold", "kfold": "k_fold",
    }
    return aliases.get(str(value), str(value))


def _canonical_budget(value: Any) -> str:
    budget = str(value).lower()
    if budget not in {"quick", "standard", "deep"}:
        raise SetupV2ValidationError("搜索预算必须为 Quick、Standard 或 Deep。", ["search_budget"])
    return budget


def _model_ids(value: Any) -> list[str]:
    if not isinstance(value, list):
        raise SetupV2ValidationError("模型范围必须是模型标识列表。", ["models"])
    return sorted({str(item).strip().lower().replace(" ", "_").replace("-", "_") for item in value if str(item).strip()})


def _task_reason(review: AIReview) -> str:
    target = review.dataset_facts.target_column or "已确认目标列"
    return f"根据目标列 {target} 的数据类型和唯一值数量，判定本次实验为{review.dataset_facts.task_type_label}任务。"


def _detailed_task_label(value: str) -> str:
    return {
        "binary_classification": "二分类",
        "multiclass_classification": "多分类",
        "regression": "回归",
    }[value]


def _task_override(decision: Optional[FieldDecision]) -> Optional[str]:
    value = _user_value(decision, None)
    if value is None:
        return None
    value = str(value)
    if value not in {"binary_classification", "multiclass_classification", "regression"}:
        raise SetupV2ValidationError("任务类型选择无效。", ["task_type"])
    return value


def _task_type_for_target(summary: DatasetSummary, target: str) -> str:
    column = next(column for column in summary.column_summaries if column.name == target)
    dtype = column.dtype.lower()
    categorical = dtype in {"string", "category", "bool", "object"} or (
        dtype == "int" and column.unique_count <= max(10, int(summary.rows * 0.2))
    )
    if categorical:
        return "binary_classification" if column.unique_count == 2 else "multiclass_classification"
    return "regression"


def _validate_task_override(summary: DatasetSummary, target: str, override: Optional[str]) -> None:
    if not override:
        return
    column = next(column for column in summary.column_summaries if column.name == target)
    dtype = column.dtype.lower()
    numeric = dtype in {"int", "integer", "float", "float64", "float32", "number", "decimal"}
    if override == "binary_classification" and column.unique_count != 2:
        raise SetupV2ValidationError("二分类要求目标变量恰好包含 2 个不同取值。", ["task_type"])
    if override == "multiclass_classification" and (
        column.unique_count < 3 or (numeric and column.unique_count > max(50, int(summary.rows * 0.2)))
    ):
        raise SetupV2ValidationError("多分类要求目标变量包含至少 3 个离散类别。", ["task_type"])
    if override == "regression" and not numeric:
        raise SetupV2ValidationError("回归要求目标变量为连续数值。", ["task_type"])


def _target_values(summary: DatasetSummary, target: str) -> list[Any]:
    values: list[Any] = []
    seen: set[str] = set()
    for row in summary.preview:
        value = row.get(target)
        key = str(value)
        if value is not None and key not in seen:
            seen.add(key)
            values.append(value)
    return values


def _task_decision(request: PlanPreviewV2Request, plan, review: AIReview) -> FieldDecision:
    supplied = request.field_decisions.get("task_type")
    override = _task_override(supplied)
    if plan.task.task_type == "regression":
        effective = "regression"
        label = "回归"
    elif plan.task.subtype == "binary":
        effective = "binary_classification"
        label = "二分类"
    else:
        effective = "multiclass_classification"
        label = "多分类"
    return FieldDecision(
        value=effective,
        display_value=label,
        source="user" if override else "planner",
        locked=bool(override),
        reason=supplied.reason if override and supplied else _task_reason(review),
    )


def _metric_reason(review: AIReview, metric: str) -> str:
    if metric == "rmse":
        return "当前目标为连续数值，RMSE 能够反映预测误差并对较大误差保持敏感。"
    imbalance = any(risk.risk_code == "CLASS_IMBALANCE" for risk in review.risks)
    if metric == "macro_f1" and imbalance:
        return "数据存在类别不均衡，Macro F1 能够分别评价各类别，避免多数类别掩盖少数类别效果。"
    if metric == "macro_f1":
        return "当前任务为多分类，Macro F1 能够平等评价各类别的识别效果。"
    return "当前任务为二分类，F1 能够综合反映查准率与查全率。"


def _validation_reason(strategy: str, group_column: Optional[str]) -> str:
    if strategy in {"group_k_fold", "leave_one_group_out"}:
        return f"检测并确认了分组字段 {group_column}，按组划分可降低同一主体跨训练集和验证集造成的数据泄漏风险。"
    if strategy == "stratified_k_fold":
        return "分类任务采用分层五折交叉验证，以保持各折类别比例并提高评估稳定性。"
    return "回归任务采用五折交叉验证，以充分利用样本并评估结果波动。"


def _model_reason(rows: int, task_type: str) -> str:
    task = "分类" if task_type == "classification" else "回归"
    return f"根据 {rows} 条样本的数据规模，为{task}任务选择线性基线与树模型进行对照验证。"


def _display_value(field: str, value: Any) -> str:
    if field == "metric":
        return {"macro_f1": "Macro F1", "f1": "F1", "rmse": "RMSE"}.get(str(value), str(value))
    if field == "validation":
        return {
            "group_k_fold": "分组五折交叉验证", "leave_one_group_out": "留一组验证",
            "stratified_k_fold": "分层五折交叉验证", "k_fold": "五折交叉验证",
        }.get(str(value), str(value))
    if field == "models":
        names = {
            "logistic_regression": "逻辑回归", "random_forest": "随机森林", "svm": "支持向量机",
            "ridge": "岭回归", "random_forest_regressor": "随机森林回归", "svr": "支持向量回归",
        }
        return "、".join(names.get(item, item) for item in value)
    if field == "search_budget":
        return str(value).capitalize()
    return str(value)


def _resource_display(value: dict[str, Any]) -> str:
    parts = []
    if value.get("flash_limit_enabled"):
        parts.append(f"Flash 存储上限 {value.get('flash_limit_kb')} KB")
    if value.get("ram_limit_enabled"):
        parts.append(f"RAM 运行占用上限 {value.get('ram_limit_kb')} KB（当前版本未支持）")
    return "；".join(parts) if parts else "未设置设备部署约束"


def _localized_issue(violation: ConstraintViolation) -> PlanPreviewIssue:
    messages = {
        "LOCKED_METRIC_CHANGED": "候选方案修改了用户锁定的评价指标。",
        "LOCKED_VALIDATION_CHANGED": "候选方案修改了用户锁定的验证策略。",
        "LOCKED_MODEL_SELECTION_CHANGED": "候选方案修改了用户锁定的模型范围。",
        "LOCKED_SEARCH_BUDGET_CHANGED": "候选方案修改了用户锁定的搜索预算。",
        "MISSING_REQUIRED_EXPERT_CONFIGURATION": "专家模式缺少用户明确配置的必需字段。",
        "MISSING_REQUIRED_PLAN_FIELD": "候选实验方案缺少必需字段。",
        "CONSTRAINT_METADATA_MISSING": "字段权限元数据缺失，无法确认方案是否越权。",
    }
    return PlanPreviewIssue(
        code=violation.code,
        field=violation.field,
        level="错误" if violation.severity == "error" else "警告",
        message=messages.get(violation.code, "实验方案未通过字段权限检查。"),
    )
