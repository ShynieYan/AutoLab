from statistics import mean, pstdev

from app.automl.config_schema import ExperimentRunResult
from app.automl.model_registry import get_model_spec
from app.evaluation.schemas import (
    EvaluationArtifact,
    FoldStabilityArtifact,
    ModelComparisonRow,
    ModelComparisonSummary,
)


def fold_stability(metric: str, values) -> FoldStabilityArtifact:
    scores = [float(value) for value in (values or []) if isinstance(value, (int, float))]
    if not scores:
        return FoldStabilityArtifact(
            metric=metric,
            status="unavailable",
            unavailable_reason="fold_scores_not_recorded",
        )
    return FoldStabilityArtifact(
        metric=metric,
        scores=scores,
        mean=mean(scores),
        std=pstdev(scores) if len(scores) > 1 else 0.0,
        minimum=min(scores),
        maximum=max(scores),
        fold_count=len(scores),
        status="available" if len(scores) >= 2 else "unavailable",
        unavailable_reason=None if len(scores) >= 2 else "at_least_two_fold_scores_required",
    )


def build_model_comparison(
    result: ExperimentRunResult,
    task_type: str,
    metric_direction: str,
    artifacts: dict[str, EvaluationArtifact],
    primary_metric: str,
    generation_failures=None,
) -> ModelComparisonSummary:
    rows: list[ModelComparisonRow] = []
    for item in result.ranking:
        detail = result.metrics.get(item.model_id, {})
        artifact = artifacts.get(item.model_id)
        try:
            spec = get_model_spec(item.model_id, task_type)
            display_name, model_type = spec.display_name_cn, spec.family
        except Exception:
            display_name, model_type = item.model_id, "unknown"
        rows.append(ModelComparisonRow(
            rank=item.rank,
            model_id=item.model_id,
            display_name=display_name,
            model_type=model_type,
            primary_metric=item.metric,
            primary_score=item.score,
            fit_time_sec=item.fit_time_sec,
            inference_status=artifact.resources.inference_status if artifact and artifact.resources else "not_generated",
            inference_latency_median_ms=artifact.resources.inference_latency_median_ms if artifact and artifact.resources else None,
            inference_latency_p95_ms=artifact.resources.inference_latency_p95_ms if artifact and artifact.resources else None,
            model_size_kb=_non_negative_int(detail.get("flash_kb")),
            fold_stability=fold_stability(item.metric, detail.get("best_fold_scores")),
            status="completed",
            is_best=item.model_id == result.best_model,
            detail_level=artifact.detail_level if artifact else "unavailable",
            roc_status=artifact.classification.roc_status if artifact and artifact.classification else "not_applicable",
            pr_status=artifact.classification.pr_status if artifact and artifact.classification else "not_applicable",
            warning_codes=[warning.code for warning in artifact.warnings] if artifact else [],
        ))
    for item in result.failed_models:
        try:
            spec = get_model_spec(item.model_id, task_type)
            display_name, model_type = spec.display_name_cn, spec.family
        except Exception:
            display_name, model_type = item.model_id, "unknown"
        rows.append(ModelComparisonRow(
            model_id=item.model_id,
            display_name=display_name,
            model_type=model_type,
            primary_metric=primary_metric,
            status="failed",
            error=item.error,
        ))
    return ModelComparisonSummary(
        task_type=task_type,
        primary_metric=primary_metric,
        metric_direction=metric_direction,
        best_model_id=result.best_model,
        rows=rows,
        generation_failures=[{
            "model_id": item.model_id,
            "code": item.code,
            "message": item.message,
        } for item in (generation_failures or [])],
        limitations=[
            "模型大小为序列化部署 bundle 的大小，不代表目标设备 Flash 实测结果。",
            "Fold 稳定性和资源信息不参与最佳模型选择。",
        ],
    )


def _non_negative_int(value):
    return int(value) if isinstance(value, (int, float)) and value >= 0 else None
