from collections import Counter
from typing import Any, Optional

from app.schemas.p0 import ColumnSummary, DatasetSummary
from app.setup.schemas import (
    AIReview,
    DatasetFacts,
    ExperimentConfigurationOptions,
    ExperimentOption,
    ReviewQuestion,
    ReviewQuestionOption,
    ReviewRisk,
    TargetDistributionItem,
)
from app.automl.model_registry import list_model_specs


def build_ai_review(summary: DatasetSummary) -> AIReview:
    target = _target_summary(summary)
    task_type, task_label = _detect_task(summary, target)
    distribution = _target_distribution(summary, target, task_type)
    missing_rate = _missing_rate(summary)
    feature_count = max(summary.columns - (1 if target else 0), 0)

    facts = DatasetFacts(
        task_type=task_type,
        task_type_label=task_label,
        target_column=target.name if target else None,
        sample_count=summary.rows,
        feature_count=feature_count,
        missing_rate=missing_rate,
        target_distribution=distribution,
    )
    return AIReview(
        dataset_id=summary.dataset_id,
        dataset_facts=facts,
        risks=_build_risks(summary, facts),
        questions=_build_questions(summary, facts),
        configuration_options=_configuration_options(task_type),
    )


def _target_summary(summary: DatasetSummary) -> Optional[ColumnSummary]:
    if not summary.target_candidates:
        return None
    name = summary.target_candidates[0]
    return next((column for column in summary.column_summaries if column.name == name), None)


def _detect_task(summary: DatasetSummary, target: Optional[ColumnSummary]) -> tuple[str, str]:
    if target is None:
        return "unknown", "任务类型待确认"
    dtype = target.dtype.lower()
    if dtype in {"string", "category", "bool", "object"}:
        if target.unique_count == 2:
            return "binary_classification", "二分类"
        return "multiclass_classification", "多分类"
    if dtype == "int" and target.unique_count <= max(10, int(summary.rows * 0.2)):
        if target.unique_count == 2:
            return "binary_classification", "二分类"
        return "multiclass_classification", "多分类"
    return "regression", "回归"


def _target_distribution(
    summary: DatasetSummary,
    target: Optional[ColumnSummary],
    task_type: str,
) -> list[TargetDistributionItem]:
    if target is None or task_type == "regression":
        return []
    values = [row.get(target.name) for row in summary.preview if row.get(target.name) is not None]
    counts = Counter(_label(value) for value in values)
    total = sum(counts.values())
    if not total:
        return []
    return [
        TargetDistributionItem(label=label, count=count, ratio=round(count / total, 6))
        for label, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]


def _label(value: Any) -> str:
    if isinstance(value, bool):
        return "是" if value else "否"
    return str(value)


def _missing_rate(summary: DatasetSummary) -> float:
    total_cells = summary.rows * summary.columns
    if not total_cells:
        return 0.0
    missing = sum(column.missing_count for column in summary.column_summaries)
    return round(missing / total_cells, 6)


def _build_risks(summary: DatasetSummary, facts: DatasetFacts) -> list[ReviewRisk]:
    risks: list[ReviewRisk] = []
    if facts.task_type == "unknown":
        risks.append(ReviewRisk(
            risk_code="TARGET_SEMANTICS_UNCONFIRMED", level="严重", title="目标列尚未确认",
            description="当前数据摘要未能确定可靠的目标列。",
            impact="无法判断实验属于分类还是回归，也无法生成可靠的评价方案。",
            suggestion="请确认业务目标及对应的目标列后再生成实验方案。",
        ))
    if facts.sample_count < 500:
        risks.append(ReviewRisk(
            risk_code="SMALL_SAMPLE", level="警告", title="样本量较小",
            description=f"当前数据集包含 {facts.sample_count} 条样本，模型评估结果可能对数据划分较敏感。",
            impact="不同验证折次之间的指标波动可能较大，模型泛化能力存在不确定性。",
            suggestion="建议采用交叉验证，并同时关注各折指标波动。",
        ))
    if facts.missing_rate > 0:
        level = "警告" if facts.missing_rate >= 0.05 else "提示"
        risks.append(ReviewRisk(
            risk_code="MISSING_VALUES", level=level, title="数据存在缺失值",
            description=f"全表缺失比例约为 {facts.missing_rate:.2%}。",
            impact="缺失模式可能影响特征有效性，并导致部分模型无法直接训练。",
            suggestion="建议在实验方案中保留缺失值处理，并检查缺失是否与目标变量相关。",
        ))
    if facts.target_distribution:
        largest = max(item.ratio for item in facts.target_distribution)
        if largest >= 0.8:
            risks.append(ReviewRisk(
                risk_code="CLASS_IMBALANCE", level="严重" if largest >= 0.9 else "警告",
                title="类别分布不均衡",
                description=f"占比最高的目标类别约为 {largest:.2%}，类别比例差异较大。",
                impact="Accuracy 可能无法真实反映模型性能，少数类别识别能力可能不足。",
                suggestion="建议优先关注 Macro F1、Recall 和 PR-AUC 等指标。",
            ))
    if summary.group_candidates:
        risks.append(ReviewRisk(
            risk_code="POSSIBLE_GROUP_LEAKAGE", level="警告", title="可能存在数据泄漏风险",
            description=f"检测到疑似分组字段：{'、'.join(summary.group_candidates)}。",
            impact="同一主体的数据若同时出现在训练集和验证集，可能导致模型性能被高估。",
            suggestion="请确认分组字段；确认后优先采用分组五折交叉验证或留一组验证。",
        ))
    if facts.feature_count >= facts.sample_count and facts.sample_count > 0:
        risks.append(ReviewRisk(
            risk_code="HIGH_DIMENSIONAL_DATA", level="警告", title="特征维度相对较高",
            description="特征数量已达到或超过样本数量。",
            impact="模型更容易过拟合，验证结果可能不稳定。",
            suggestion="建议限制模型复杂度，并在后续实验中评估特征筛选方案。",
        ))
    return risks


def _build_questions(summary: DatasetSummary, facts: DatasetFacts) -> list[ReviewQuestion]:
    questions = [ReviewQuestion(
        question_code="CONFIRM_TARGET",
        question="请确认本次实验需要预测的目标列。",
        options=[ReviewQuestionOption(value=name, label=name) for name in summary.target_candidates],
    )]
    if summary.group_candidates:
        questions.append(ReviewQuestion(
            question_code="CONFIRM_GROUP",
            question="这些字段是否代表受试者、患者、用户或其他独立分组？",
            options=[
                *[ReviewQuestionOption(value=name, label=name) for name in summary.group_candidates],
                ReviewQuestionOption(value=None, label="不使用分组字段"),
            ],
        ))
    if facts.task_type == "binary_classification" and facts.target_distribution:
        questions.append(ReviewQuestion(
            question_code="CONFIRM_POSITIVE_CLASS",
            question="请确认业务上需要重点识别的正类。",
            options=[ReviewQuestionOption(value=item.label, label=item.label) for item in facts.target_distribution],
        ))
    return questions


def _configuration_options(task_type: str) -> ExperimentConfigurationOptions:
    classification = task_type in {"binary_classification", "multiclass_classification", "unknown"}
    metrics = [
        ExperimentOption(value="f1", label="F1", description="综合评价查准率与查全率，适合二分类任务。"),
        ExperimentOption(value="macro_f1", label="Macro F1", description="平等评价每个类别，适合多分类或类别不均衡数据。"),
        ExperimentOption(value="accuracy", label="Accuracy", description="评价总体预测正确率，适合类别相对均衡的数据。"),
    ] if classification else [
        ExperimentOption(value="rmse", label="RMSE", description="对较大预测误差更敏感。"),
        ExperimentOption(value="mae", label="MAE", description="直接反映平均绝对预测误差。"),
        ExperimentOption(value="r2", label="R²", description="评价模型对目标变量波动的解释程度。"),
    ]
    registry_task = "classification" if classification else "regression"
    models = [ExperimentOption(
        value=spec.model_id,
        label=spec.display_name_cn,
        description=f"{spec.family}模型；训练成本{spec.training_cost_level}，内存等级{spec.memory_level}。",
        available=spec.available,
        unavailable_reason=spec.excluded_reason,
    ) for spec in list_model_specs(registry_task)]
    validations = [
        ExperimentOption(
            value="stratified_k_fold" if classification else "k_fold",
            label="分层五折交叉验证" if classification else "五折交叉验证",
            description="保持各折类别比例，适合分类任务。" if classification else "将样本划分为五折，适合回归任务。",
        ),
        ExperimentOption(value="group_k_fold", label="分组五折交叉验证", description="按主体字段划分五折，至少需要 5 个不同分组。"),
        ExperimentOption(value="leave_one_group_out", label="留一组验证", description="每次留出一个完整分组进行验证。"),
    ]
    return ExperimentConfigurationOptions(
        metrics=metrics,
        validations=validations,
        models=models,
        search_budgets=[
            ExperimentOption(value="quick", label="Quick", description="用于快速验证实验可行性。"),
            ExperimentOption(value="standard", label="Standard", description="兼顾搜索覆盖范围与计算成本。"),
        ],
    )
