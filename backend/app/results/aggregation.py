from collections import Counter
import re
from typing import Any, Optional
from app.analyst.schemas import AnalystInput
from app.automl.model_registry import UnsupportedModelError, get_model_spec
from app.analyst.service import analyze_experiment
from app.evaluation.artifact_service import get_artifact_status, get_model_artifact
from app.evaluation.schemas import EvaluationArtifact
from app.evaluation.store import InMemoryEvaluationArtifactStore, default_evaluation_artifact_store
from app.results.context_store import ResultsContext
from app.results.schemas import (
    EvaluationModelSummary,
    EvaluationSummary,
    ExperimentSummaryResponse,
    ExperimentDecisionExplanation,
    ExperimentSourceSummary,
    ResultPresentationContext,
    RunSummaryInfo,
)
from app.run.schemas import RunRecord
from app.schemas.p0 import DatasetSummary
from app.schemas.p1 import ClassDistributionItem, DatasetSummaryV1, TargetProfile

def build_experiment_summary(
    record: RunRecord,
    context: ResultsContext,
    artifact_store: InMemoryEvaluationArtifactStore = default_evaluation_artifact_store,
) -> ExperimentSummaryResponse:
    if record.result is None:
        raise ValueError("Experiment result is not available yet.")
    confirmed_plan = record.confirmed_plan_snapshot
    analysis = analyze_experiment(AnalystInput(run_id=record.run_id, result=record.result, dataset_summary=_to_v1(context.dataset_summary, context.plan), experiment_plan=context.plan, compile_feedback=record.compile_feedback, confirmed_plan=confirmed_plan))
    evaluation_summary = _safe_evaluation_summary(record, artifact_store)
    model_ids = {item.model_id for item in record.result.ranking}
    model_ids.update(item.model_id for item in record.result.failed_models)
    model_display_names: dict[str, str] = {}
    for model_id in model_ids:
        try:
            model_display_names[model_id] = get_model_spec(model_id).display_name_cn
        except (KeyError, UnsupportedModelError):
            model_display_names[model_id] = model_id
    analysis = _localized_analysis(analysis, model_display_names)
    return ExperimentSummaryResponse(
        run=RunSummaryInfo(run_id=record.run_id, experiment_id=record.experiment_id, status=record.status, error=record.error, presentation=_presentation_context(record, context)),
        result=record.result,
        analysis=analysis,
        evaluation_summary=evaluation_summary,
        experiment_source=_experiment_source(confirmed_plan),
        model_display_names=model_display_names,
        model_comparison=_safe_model_comparison(record.run_id, artifact_store),
    )


def _safe_model_comparison(run_id: str, artifact_store) -> Optional[object]:
    try:
        return artifact_store.get_comparison_summary(run_id)
    except Exception:
        return None


def _localized_analysis(report, model_names: dict[str, str]):
    """Localize structured Analyst output at the API presentation boundary."""
    model = model_names.get(report.best_model, report.best_model or "暂无有效模型")
    metric = report.primary_metric
    reasons = []
    for item in report.reasons:
        message = item.message
        if item.code == "BEST_SCORE":
            message = f"{model} 在 {metric} 上取得最高分（{report.score:.6f}）。" if report.score is not None else f"{model} 取得当前最高分。"
        elif item.code == "MODEL_LEAD":
            values = re.findall(r"-?\d+(?:\.\d+)?%?", item.message)
            message = f"最佳模型相对第二名领先 {values[0]}" + (f"（相对提升 {values[1]}）" if len(values) > 1 else "") + "。"
        elif item.code == "STABLE_CV":
            values = re.findall(r"-?\d+(?:\.\d+)?", item.message)
            message = f"交叉验证结果稳定（{values[0]} 折，均值 {values[1]}，标准差 {values[2]}）。" if len(values) >= 3 else "交叉验证结果稳定。"
        elif item.code == "SINGLE_SUCCESSFUL_MODEL":
            message = "当前只有一个模型产生有效分数，尚不能判断模型间优势。"
        elif item.code == "MEMORY_CONSTRAINT_SATISFIED":
            values = re.findall(r"-?\d+(?:\.\d+)?", item.message)
            message = f"数据内存占用 {values[0]} KB，未超过限制 {values[1]} KB。" if len(values) >= 2 else "已满足配置的内存限制。"
        reasons.append(item.model_copy(update={"message": message}))
    warnings = []
    for item in report.warnings:
        message = item.message
        values = re.findall(r"-?\d+(?:\.\d+)?%?", message)
        translations = {
            "NO_VALID_MODEL": "没有模型产生可用于排名的有效分数。",
            "RESULT_BEST_MODEL_MISMATCH": "结果记录的最佳模型与按指标方向重新排序后的模型不一致。",
            "CV_STABILITY_UNAVAILABLE": "有效折分数少于两个，无法评估交叉验证稳定性。",
            "UNSTABLE_VALIDATION": f"不同验证折之间波动较大（均值 {values[0]}，标准差 {values[1]}）。" if len(values) >= 2 else "不同验证折之间波动较大。",
            "SMALL_DATASET": f"数据集仅包含 {values[0]} 行，模型泛化能力可能受限。" if values else "数据规模较小，模型泛化能力可能受限。",
            "HIGH_MISSING_RATE": f"数据整体缺失率为 {values[0]}。" if values else "数据整体缺失率较高。",
            "CLASS_IMBALANCE": f"少数类别占比为 {values[0]}，需关注类别识别差异。" if values else "目标类别分布不均衡。",
            "MEMORY_LIMIT_EXCEEDED": f"数据内存占用 {values[0]} KB，超过限制 {values[1]} KB。" if len(values) >= 2 else "数据内存占用超过配置限制。",
            "MEMORY_ASSESSMENT_UNAVAILABLE": "已设置内存限制，但本次运行没有保存完整的内存评估。",
            "POSSIBLE_DATA_LEAKAGE": "检测到分组字段，但实际执行未使用分组验证，可能导致性能高估。",
        }
        warnings.append(item.model_copy(update={"message": translations.get(item.code, message)}))
    if report.best_model is None:
        summary = "本次实验没有产生可接受的有效模型。"
    elif report.recommendation == "save_model":
        summary = f"{model} 在 {metric} 上表现最佳，当前未发现需要优先处理的风险。"
    elif report.recommendation == "accept_with_warning":
        summary = f"{model} 在 {metric} 上表现最佳，结果可用，但需要结合已识别风险进行判断。"
    else:
        summary = f"{model} 在 {metric} 上表现最佳；接受模型前应先复核已识别风险。"
    return report.model_copy(update={"reasons": reasons, "warnings": warnings, "summary": summary})


def _presentation_context(record: RunRecord, context: ResultsContext) -> ResultPresentationContext:
    """Resolve display facts using persisted backend sources in priority order."""
    confirmed = record.confirmed_plan_snapshot
    plan = confirmed.experiment_plan if confirmed is not None else (record.experiment_plan_snapshot or context.plan)
    metadata = record.experiment_metadata
    result = record.result

    if confirmed is not None:
        source = "confirmed_plan"
    elif record.experiment_plan_snapshot is not None or context.plan is not None:
        source = "experiment_plan"
    elif metadata is not None:
        source = "run_metadata"
    else:
        source = "legacy_result"

    experiment_name = getattr(plan, "experiment_name", None)
    dataset_id = getattr(plan, "dataset_id", None) or getattr(metadata, "dataset_id", None)
    dataset_name = getattr(plan, "filename", None)
    task = getattr(getattr(plan, "task", None), "task_type", None) or getattr(metadata, "task_type", None)
    target = getattr(plan, "target_column", None) or getattr(metadata, "target", None)
    group = getattr(plan, "group_column", None) if plan is not None else getattr(metadata, "group", None)
    metric = getattr(getattr(plan, "metric", None), "primary", None) or getattr(metadata, "metric", None)
    validation = getattr(getattr(plan, "validation", None), "strategy", None) or getattr(metadata, "validation", None)
    model_ids = [item.id for item in getattr(getattr(plan, "models", None), "included", [])]
    if not model_ids and metadata is not None:
        model_ids = list(metadata.models)
    if not model_ids and result is not None:
        model_ids = [item.model_id for item in result.ranking]
    search_budget = getattr(plan, "trial_budget", None) or getattr(metadata, "search_budget", None)
    resources = getattr(plan, "resource_constraints", None)
    resource_constraints = resources.model_dump(mode="json") if hasattr(resources, "model_dump") else (resources or {})

    facts = {
        "experiment_name": experiment_name,
        "dataset_id": dataset_id,
        "dataset_name": dataset_name,
        "task_type": task,
        "target": target,
        "metric": metric,
        "validation": validation,
        "search_budget": search_budget,
    }
    return ResultPresentationContext(
        experiment_name=experiment_name,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        task_type=task,
        target=target,
        group=group,
        metric=metric,
        validation=validation,
        model_ids=model_ids,
        search_budget=search_budget,
        resource_constraints=resource_constraints,
        plan_available=plan is not None,
        source=source,
        missing_fields=[key for key, value in facts.items() if value is None],
    )


_DECISION_LABELS = {
    "target": "目标变量",
    "group": "分组字段",
    "features": "特征范围",
    "metric": "评价指标",
    "validation": "验证策略",
    "models": "模型范围",
    "search_budget": "搜索预算",
    "resource_constraints": "资源限制",
}


def _experiment_source(confirmed_plan) -> Optional[ExperimentSourceSummary]:
    if confirmed_plan is None:
        return None
    plan = confirmed_plan.experiment_plan
    decisions = [
        ExperimentDecisionExplanation(
            field=field,
            label=_DECISION_LABELS.get(field, field),
            value=decision.value,
            display_value=decision.display_value,
            source=decision.source,
            locked=decision.locked,
            reason=decision.reason,
        )
        for field, decision in confirmed_plan.field_decisions.items()
    ]
    return ExperimentSourceSummary(
        plan_id=confirmed_plan.plan_id,
        revision=confirmed_plan.revision,
        control_mode=confirmed_plan.experiment_control.mode,
        confirmed_at=confirmed_plan.confirmed_at,
        dataset_id=confirmed_plan.dataset_id,
        task_type=plan.task.task_type,
        target=plan.target_column,
        group=plan.group_column,
        metric=plan.metric.primary,
        validation=plan.validation.strategy,
        models=[model.display_name for model in plan.models.included],
        search_budget=plan.trial_budget,
        decisions=decisions,
    )


def _safe_evaluation_summary(
    record: RunRecord,
    artifact_store: InMemoryEvaluationArtifactStore,
) -> EvaluationSummary:
    try:
        return _build_evaluation_summary(record, artifact_store)
    except Exception:
        return EvaluationSummary(
            available=False,
            best_model_id=record.result.best_model if record.result else None,
            unavailable_reason="evaluation_summary_unavailable",
        )


def _build_evaluation_summary(
    record: RunRecord,
    artifact_store: InMemoryEvaluationArtifactStore,
) -> EvaluationSummary:
    result = record.result
    if result is None:
        raise ValueError("Experiment result is not available yet.")
    status = get_artifact_status(record.run_id, artifact_store)
    models: list[EvaluationModelSummary] = []
    for ranking_item in result.ranking:
        try:
            artifact = get_model_artifact(record.run_id, ranking_item.model_id, artifact_store)
        except Exception:
            models.append(EvaluationModelSummary(
                model_id=ranking_item.model_id,
                available=False,
                detail_level="unavailable",
                warning_codes=["EVALUATION_ARTIFACT_READ_FAILED"],
            ))
            continue
        if artifact is None:
            models.append(EvaluationModelSummary(
                model_id=ranking_item.model_id,
                available=False,
                detail_level="unavailable",
            ))
            continue
        models.append(_to_evaluation_model_summary(artifact))
    available = any(model.available for model in models)
    return EvaluationSummary(
        available=available,
        best_model_id=result.best_model,
        models=models,
        generation_failure_count=len(status.generation_failures),
        store_failure_count=len(status.store_failures),
        unavailable_reason=None if available else "evaluation_artifact_not_generated",
    )


def _to_evaluation_model_summary(artifact: EvaluationArtifact) -> EvaluationModelSummary:
    confusion_matrix = None
    confusion_matrix_available_in_detail = False
    if artifact.classification is not None:
        candidate = artifact.classification.confusion_matrix
        confusion_matrix_available_in_detail = True
        if len(candidate.labels) <= 20:
            confusion_matrix = candidate.model_copy(deep=True)
    return EvaluationModelSummary(
        model_id=artifact.model_id,
        available=True,
        detail_level=artifact.detail_level,
        task_type=artifact.task_type,
        scalar_metrics=dict(artifact.scalar_metrics),
        prediction_coverage=artifact.prediction_coverage.model_copy(deep=True),
        warning_codes=[warning.code for warning in artifact.warnings],
        confusion_matrix=confusion_matrix,
        confusion_matrix_available_in_detail=confusion_matrix_available_in_detail,
    )

def _to_v1(summary: Optional[DatasetSummary], plan: Any) -> DatasetSummaryV1:
    if summary is None:
        return DatasetSummaryV1(dataset_id=plan.dataset_id, filename=plan.filename, source_path=plan.source_path, format=plan.filename.rsplit(".", 1)[-1] if "." in plan.filename else "unknown", rows=plan.rows, columns=plan.columns, feature_count=len(plan.feature_columns), missing_rate=0, group_columns=[plan.group_column] if plan.group_column else [])
    cells = summary.rows * summary.columns
    missing = sum(column.missing_count for column in summary.column_summaries)
    return DatasetSummaryV1(dataset_id=summary.dataset_id, filename=summary.filename, source_path=summary.source_path, file_size_bytes=summary.file_size_bytes, format=summary.format, rows=summary.rows, columns=summary.columns, feature_count=len(plan.feature_columns), missing_rate=missing / cells if cells else 0, target_profile=_target_profile(summary, plan.target_column), group_columns=list(dict.fromkeys([*summary.group_candidates, *([plan.group_column] if plan.group_column else [])])), column_summaries=summary.column_summaries)

def _target_profile(summary: DatasetSummary, target: str) -> Optional[TargetProfile]:
    column = next((item for item in summary.column_summaries if item.name == target), None)
    if column is None:
        return None
    counts = Counter(str(row[target]) for row in summary.preview if row.get(target) is not None)
    total = sum(counts.values())
    distribution = [ClassDistributionItem(label=label, count=count, ratio=count / total) for label, count in sorted(counts.items())] if total and column.dtype in {"string", "category", "bool", "object", "int"} else []
    positive = [item.count for item in distribution if item.count]
    return TargetProfile(column=target, dtype=column.dtype, unique_count=column.unique_count, class_distribution=distribution, imbalance_ratio=max(positive) / min(positive) if len(positive) > 1 else None)
