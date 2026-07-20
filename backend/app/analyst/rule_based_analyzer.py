from math import sqrt
from typing import Any, Mapping, Optional

from app.analyst.base import ExperimentAnalyzer
from app.analyst.schemas import AnalystInput, AnalystPolicy
from app.schemas.p1 import (
    AnalysisReport,
    AnalysisWarning,
    MetricDirection,
    RecommendationReason,
)


MINIMIZE_METRICS = {"rmse", "mae", "mse", "log_loss"}
GROUP_VALIDATION_STRATEGIES = {"group_k_fold", "leave_one_group_out"}


class RuleBasedAnalyzer(ExperimentAnalyzer):
    def __init__(self, policy: Optional[AnalystPolicy] = None) -> None:
        self.policy = policy or AnalystPolicy()

    def analyze(self, analyst_input: AnalystInput) -> AnalysisReport:
        result = analyst_input.result
        plan = analyst_input.experiment_plan
        primary_metric = _primary_metric(result, plan)
        direction = analyst_input.metric_direction or _metric_direction(primary_metric)
        ranking = _safe_ranking(result)
        ranked = sorted(ranking, key=_score, reverse=direction == "maximize")
        valid_ranked = [item for item in ranked if _model_id(item) and _finite_score(item) is not None]

        if not valid_ranked:
            return AnalysisReport(
                experiment_id=_experiment_id(result, plan),
                run_id=analyst_input.run_id,
                round_id=analyst_input.round_id,
                best_model=None,
                primary_metric=primary_metric,
                metric_direction=direction,
                score=None,
                recommendation="no_valid_model",
                reasons=[],
                warnings=[
                    AnalysisWarning(
                        code="NO_VALID_MODEL",
                        severity="critical",
                        message="No model produced a valid ranked score.",
                    )
                ],
                summary="No model completed with a valid result.",
            )

        best = valid_ranked[0]
        best_model = _model_id(best)
        best_score = _finite_score(best)
        reasons = [
            RecommendationReason(
                code="BEST_SCORE",
                message=f"{best_model} achieved the best {primary_metric} score ({best_score:.6f}).",
            )
        ]
        warnings: list[AnalysisWarning] = []

        declared_best = getattr(result, "best_model", None)
        if declared_best and declared_best != best_model:
            warnings.append(
                AnalysisWarning(
                    code="RESULT_BEST_MODEL_MISMATCH",
                    severity="warning",
                    message=f"Result names {declared_best} as best, but direction-aware ranking selects {best_model}.",
                )
            )

        _append_model_lead(reasons, valid_ranked, direction)
        _append_stability(reasons, warnings, result, best_model, self.policy)
        _append_resource_assessment(reasons, warnings, result)
        _append_dataset_risks(warnings, analyst_input, self.policy)
        _append_validation_risk(warnings, analyst_input)

        critical = any(warning.severity == "critical" for warning in warnings)
        unstable = any(warning.code == "UNSTABLE_VALIDATION" for warning in warnings)
        if critical or unstable:
            recommendation = "review_risk"
        elif warnings:
            recommendation = "accept_with_warning"
        else:
            recommendation = "save_model"

        summary = f"{best_model} achieved the best validation performance for {primary_metric}."
        if recommendation == "accept_with_warning":
            summary += " The result is usable with the reported warnings."
        elif recommendation == "review_risk":
            summary += " Review the reported risks before accepting the model."

        return AnalysisReport(
            experiment_id=_experiment_id(result, plan),
            run_id=analyst_input.run_id,
            round_id=analyst_input.round_id,
            best_model=best_model,
            primary_metric=primary_metric,
            metric_direction=direction,
            score=best_score,
            recommendation=recommendation,
            reasons=reasons,
            warnings=warnings,
            summary=summary,
        )


def _safe_ranking(result: Any) -> list[Any]:
    ranking = getattr(result, "ranking", None)
    return list(ranking) if ranking else []


def _model_id(item: Any) -> Optional[str]:
    value = item.get("model_id") if isinstance(item, Mapping) else getattr(item, "model_id", None)
    return str(value) if value else None


def _finite_score(item: Any) -> Optional[float]:
    value = item.get("score") if isinstance(item, Mapping) else getattr(item, "score", None)
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    return score if score == score and abs(score) != float("inf") else None


def _score(item: Any) -> float:
    score = _finite_score(item)
    return score if score is not None else float("-inf")


def _primary_metric(result: Any, plan: Any) -> str:
    ranking = _safe_ranking(result)
    if ranking:
        first = ranking[0]
        metric = first.get("metric") if isinstance(first, Mapping) else getattr(first, "metric", None)
        if metric:
            return str(metric)
    plan_metric = getattr(getattr(plan, "metric", None), "primary", None)
    return str(plan_metric or "unknown")


def _metric_direction(metric: str) -> MetricDirection:
    return "minimize" if metric.lower() in MINIMIZE_METRICS else "maximize"


def _experiment_id(result: Any, plan: Any) -> str:
    return str(getattr(result, "experiment_id", None) or getattr(plan, "experiment_name", "unknown"))


def _append_model_lead(reasons: list[RecommendationReason], ranking: list[Any], direction: MetricDirection) -> None:
    if len(ranking) < 2:
        reasons.append(RecommendationReason(code="SINGLE_SUCCESSFUL_MODEL", message="Only one model has a valid score."))
        return
    best = _finite_score(ranking[0])
    second = _finite_score(ranking[1])
    if best is None or second is None:
        return
    gap = best - second if direction == "maximize" else second - best
    relative = gap / abs(second) if second else None
    relative_text = f" ({relative:.2%} relative)" if relative is not None else ""
    reasons.append(
        RecommendationReason(
            code="MODEL_LEAD",
            message=f"The best model leads the second-ranked model by {gap:.6f}{relative_text}.",
        )
    )


def _append_stability(
    reasons: list[RecommendationReason],
    warnings: list[AnalysisWarning],
    result: Any,
    best_model: str,
    policy: AnalystPolicy,
) -> None:
    metrics = getattr(result, "metrics", None)
    model_metrics = metrics.get(best_model, {}) if isinstance(metrics, Mapping) else {}
    fold_scores = model_metrics.get("best_fold_scores") if isinstance(model_metrics, Mapping) else None
    valid_scores = []
    for value in fold_scores or []:
        try:
            score = float(value)
        except (TypeError, ValueError):
            continue
        if score == score and abs(score) != float("inf"):
            valid_scores.append(score)
    if len(valid_scores) < 2:
        warnings.append(
            AnalysisWarning(
                code="CV_STABILITY_UNAVAILABLE",
                severity="info",
                message="At least two valid fold scores are required for stability analysis.",
            )
        )
        return
    mean = sum(valid_scores) / len(valid_scores)
    std = sqrt(sum((value - mean) ** 2 for value in valid_scores) / len(valid_scores))
    if std < policy.unstable_cv_std:
        reasons.append(
            RecommendationReason(
                code="STABLE_CV",
                message=f"Cross-validation is stable across {len(valid_scores)} folds (mean={mean:.6f}, std={std:.6f}).",
            )
        )
    else:
        warnings.append(
            AnalysisWarning(
                code="UNSTABLE_VALIDATION",
                severity="warning",
                message=f"Cross-validation varies across folds (mean={mean:.6f}, std={std:.6f}).",
            )
        )


def _append_dataset_risks(warnings: list[AnalysisWarning], analyst_input: AnalystInput, policy: AnalystPolicy) -> None:
    dataset = analyst_input.dataset_summary
    if dataset.rows < policy.small_dataset_rows:
        warnings.append(
            AnalysisWarning(
                code="SMALL_DATASET",
                severity="warning",
                message=f"Dataset has {dataset.rows} rows; generalization may be limited.",
            )
        )
    if dataset.missing_rate >= policy.high_missing_rate:
        warnings.append(
            AnalysisWarning(
                code="HIGH_MISSING_RATE",
                severity="warning",
                message=f"Overall missing rate is {dataset.missing_rate:.2%}.",
            )
        )
    task_type = getattr(getattr(analyst_input.experiment_plan, "task", None), "task_type", None)
    profile = dataset.target_profile
    if task_type != "classification" or profile is None or not profile.class_distribution:
        return
    minority_ratio = min(item.ratio for item in profile.class_distribution)
    if minority_ratio < policy.severe_imbalance_minority_ratio:
        warnings.append(
            AnalysisWarning(
                code="CLASS_IMBALANCE",
                severity="warning",
                message=f"Minority class ratio is {minority_ratio:.2%}.",
            )
        )


def _append_resource_assessment(
    reasons: list[RecommendationReason], warnings: list[AnalysisWarning], result: Any
) -> None:
    metrics = getattr(result, "metrics", None)
    report = metrics.get("_deployment_constraints", {}) if isinstance(metrics, Mapping) else {}
    if not isinstance(report, Mapping) or not report.get("flash_limit_enabled"):
        return
    limit = report.get("flash_limit_kb")
    evaluations = report.get("flash_evaluations", {})
    if not isinstance(evaluations, Mapping):
        return
    exceeded = [name for name, item in evaluations.items() if isinstance(item, Mapping) and item.get("satisfied") is False]
    if exceeded:
        warnings.append(
            AnalysisWarning(
                code="FLASH_LIMIT_FILTERED_MODELS",
                severity="warning",
                message=f"Flash limit ({limit} KB) filtered models: {', '.join(exceeded)}.",
            )
        )
    if evaluations and not exceeded:
        reasons.append(
            RecommendationReason(
                code="FLASH_CONSTRAINT_SATISFIED",
                message=f"All ranked deployment bundles satisfy the Flash limit ({limit} KB).",
            )
        )
def _append_validation_risk(warnings: list[AnalysisWarning], analyst_input: AnalystInput) -> None:
    planned = getattr(getattr(analyst_input.experiment_plan, "validation", None), "strategy", None)
    confirmed_group = getattr(analyst_input.experiment_plan, "group_column", None) or getattr(
        getattr(analyst_input.experiment_plan, "validation", None), "group_column", None
    )
    if not confirmed_group:
        return
    actual = planned
    feedback = analyst_input.compile_feedback
    adjustments = getattr(feedback, "validation_adjustments", None) if feedback is not None else None
    for adjustment in adjustments or []:
        if getattr(adjustment, "field", None) == "validation.strategy":
            actual = getattr(adjustment, "compiled_value", None) or actual
    if actual not in GROUP_VALIDATION_STRATEGIES:
        warnings.append(
            AnalysisWarning(
                code="POSSIBLE_DATA_LEAKAGE",
                severity="critical",
                message=(
                    f"已确认分组字段 {confirmed_group}，但实际验证策略为 {actual or '未知'}"
                    f"（方案：{planned or '未知'}），主体隔离未得到保证。"
                ),
            )
        )
