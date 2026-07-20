from statistics import pstdev
from typing import Optional

from app.evaluation.schemas import EvaluationArtifact
from app.optimization.schemas import OptimizationInsight
from app.run.schemas import RunRecord, RunStatus


ACCURACY_MACRO_F1_GAP = 0.10
ROC_PR_AUC_GAP = 0.15
GROUP_VALIDATION_SCORE_GAP = 0.05
TOP1_TOP3_GAP = 0.02
CV_STD_THRESHOLD = 0.05

_GROUP_STRATEGIES = {"group_k_fold", "groupkfold", "logo", "leave_one_group_out"}
_NON_GROUP_KFOLD = {"k_fold", "kfold", "stratified_k_fold", "stratifiedkfold"}
_MINIMIZE_METRICS = {"mae", "mse", "rmse", "log_loss"}


def evaluation_metric_rules(artifact: Optional[EvaluationArtifact]) -> list[OptimizationInsight]:
    if artifact is None:
        return []
    metrics = artifact.scalar_metrics
    insights: list[OptimizationInsight] = []
    accuracy, macro_f1 = metrics.get("accuracy"), metrics.get("macro_f1")
    if accuracy is not None and macro_f1 is not None and accuracy - macro_f1 >= ACCURACY_MACRO_F1_GAP:
        insights.append(OptimizationInsight(
            id="metric_accuracy_macro_f1_gap", type="metric_issue", severity="important",
            title="整体准确率可能掩盖类别差异",
            description="Accuracy明显高于Macro F1，部分类别的识别质量可能低于总体表现。",
            evidence=[f"Accuracy={accuracy:.4f}", f"Macro F1={macro_f1:.4f}", f"差值={accuracy - macro_f1:.4f}"],
            recommendation="优先结合Macro F1和逐类指标评估，并检查少数类别的召回率与F1。",
            source="Evaluation Rule",
        ))
    roc_auc, pr_auc = metrics.get("roc_auc"), metrics.get("pr_auc")
    if roc_auc is not None and pr_auc is not None and roc_auc - pr_auc >= ROC_PR_AUC_GAP:
        insights.append(OptimizationInsight(
            id="metric_roc_pr_auc_gap", type="metric_issue", severity="warning",
            title="正类比例可能影响实际识别效果",
            description="ROC-AUC明显高于PR-AUC，排序能力较好，但正类预测质量可能受到类别比例影响。",
            evidence=[f"ROC-AUC={roc_auc:.4f}", f"PR-AUC={pr_auc:.4f}", f"差值={roc_auc - pr_auc:.4f}"],
            recommendation="重点检查Precision-Recall曲线、正类召回率，并结合业务代价评估阈值。",
            source="Evaluation Rule",
        ))
    return insights


def model_gap_rule(record: RunRecord) -> list[OptimizationInsight]:
    ranking = record.result.ranking if record.result else []
    if len(ranking) < 3:
        return []
    gap = abs(ranking[0].score - ranking[2].score)
    if gap > TOP1_TOP3_GAP:
        return []
    return [OptimizationInsight(
        id="model_top1_top3_close", type="model_issue", severity="info",
        title="候选模型表现接近",
        description="排行榜第一名与第三名差距较小，当前模型池尚未体现明显性能分层。",
        evidence=[f"Top1 {ranking[0].model_id}={ranking[0].score:.4f}", f"Top3 {ranking[2].model_id}={ranking[2].score:.4f}", f"差值={gap:.4f}"],
        recommendation="优先核对稳定性、推理成本和可解释性；仅扩大搜索预算的边际收益可能有限。",
        source="Evaluation Rule",
    )]


def stability_rule(record: RunRecord) -> list[OptimizationInsight]:
    if not record.result or not record.result.best_model:
        return []
    scores = record.result.metrics.get(record.result.best_model, {}).get("best_fold_scores")
    if not isinstance(scores, list):
        return []
    numeric = [float(value) for value in scores if isinstance(value, (int, float))]
    if len(numeric) < 2:
        return []
    std = pstdev(numeric)
    if std < CV_STD_THRESHOLD:
        return []
    return [OptimizationInsight(
        id="stability_cv_std_high", type="stability_issue", severity="important",
        title="交叉验证稳定性不足",
        description="最佳模型在不同验证折上的分数波动较大，当前结果可能对样本划分敏感。",
        evidence=[f"最佳模型={record.result.best_model}", f"CV标准差={std:.4f}", f"阈值={CV_STD_THRESHOLD:.4f}"],
        recommendation="检查分组与分层策略，必要时增加验证折数或降低模型复杂度。",
        source="Evaluation Rule",
    )]


def resource_rule(record: RunRecord) -> list[OptimizationInsight]:
    report = record.result.metrics.get("_deployment_constraints", {}) if record.result else {}
    evaluations = report.get("flash_evaluations", {}) if isinstance(report, dict) else {}
    exceeded = {
        model_id: item for model_id, item in evaluations.items()
        if isinstance(item, dict) and item.get("satisfied") is False
    } if isinstance(evaluations, dict) else {}
    if not exceeded:
        return []
    limit = report.get("flash_limit_kb")
    evidence = [f"Flash limit={limit} KB"]
    evidence.extend(f"{model_id}={item.get('actual_flash_kb')} KB" for model_id, item in exceeded.items())
    return [OptimizationInsight(
        id="deployment_flash_limit_filtered", type="resource_issue", severity="important",
        title="部分模型不满足 Flash 约束",
        description="训练后的完整部署对象超过设备 Flash 上限，相关模型已从最终排名中排除。",
        evidence=evidence,
        recommendation="选择更紧凑的模型或在确认设备 Flash 容量后调整部署上限。",
        source="Evaluation Rule",
    )]


def validation_history_rule(current: RunRecord, history: list[RunRecord]) -> list[OptimizationInsight]:
    metadata = current.experiment_metadata
    best = _best_score(current)
    if metadata is None or best is None or _normalize(metadata.validation) not in _GROUP_STRATEGIES:
        return []
    candidates = []
    for record in history:
        other = record.experiment_metadata
        other_best = _best_score(record)
        if record.run_id == current.run_id or record.status != RunStatus.COMPLETED or other is None or other_best is None:
            continue
        if other.dataset_id == metadata.dataset_id and other.metric == metadata.metric and _normalize(other.validation) in _NON_GROUP_KFOLD:
            candidates.append((record, other_best))
    if not candidates:
        return []
    baseline, baseline_score = max(candidates, key=lambda item: item[0].created_time or item[0].created_at)
    direction = "minimize" if metadata.metric.lower() in _MINIMIZE_METRICS else "maximize"
    degradation = (best - baseline_score) if direction == "minimize" else (baseline_score - best)
    if degradation < GROUP_VALIDATION_SCORE_GAP:
        return []
    return [OptimizationInsight(
        id="validation_group_split_drop", type="validation_issue", severity="important",
        title="分组验证后性能明显下降",
        description="同一数据集使用Group验证后的表现低于非分组K-Fold，先前结果可能受到主体交叉带来的高估影响。",
        evidence=[f"当前Run={current.run_id}，{metadata.validation}={best:.4f}", f"历史Run={baseline.run_id}，{baseline.experiment_metadata.validation}={baseline_score:.4f}", f"按指标方向计算的下降={degradation:.4f}"],
        recommendation="保留Group验证作为主要可信结果，并检查主体标识字段是否完整，避免同一主体跨训练集和验证集。",
        source="Experiment History Rule",
    )]


def _best_score(record: RunRecord) -> Optional[float]:
    if not record.result or not record.result.ranking:
        return None
    item = next((row for row in record.result.ranking if row.model_id == record.result.best_model), record.result.ranking[0])
    return item.score


def _normalize(value: str) -> str:
    return value.lower().replace("-", "_").replace(" ", "_")
