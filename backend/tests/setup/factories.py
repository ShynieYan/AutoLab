from app.schemas.p0 import ColumnSummary, DatasetSummary
from app.schemas.p1 import ExperimentControl
from app.setup.rule_review import build_ai_review
from app.setup.schemas import FieldDecision, PlanPreviewV2Request


def make_classification_summary(imbalanced: bool = True) -> DatasetSummary:
    labels = ["阳性"] * (9 if imbalanced else 5) + ["阴性"] * (1 if imbalanced else 5)
    preview = [
        {"patient_id": f"P{index // 2}", "feature": float(index), "target": label}
        for index, label in enumerate(labels)
    ]
    return DatasetSummary(
        dataset_id="dataset-abcdef123456",
        filename="medical_features.csv",
        format="csv",
        rows=len(preview),
        columns=3,
        preview=preview,
        column_summaries=[
            ColumnSummary(name="patient_id", dtype="string", missing_count=0, missing_ratio=0, unique_count=5, role_hint="group"),
            ColumnSummary(name="feature", dtype="float", missing_count=1, missing_ratio=0.1, unique_count=9),
            ColumnSummary(name="target", dtype="string", missing_count=0, missing_ratio=0, unique_count=2, role_hint="target"),
        ],
        target_candidates=["target"],
        group_candidates=["patient_id"],
    )


def user_decision(value, reason: str = "用户已确认该实验配置。", locked: bool = False) -> FieldDecision:
    return FieldDecision(value=value, source="user", locked=locked, reason=reason)


def make_request(mode: str = "ai_auto", extra_decisions=None) -> PlanPreviewV2Request:
    summary = make_classification_summary()
    decisions = {
        "target": user_decision("target", "目标列代表需要预测的临床结局。"),
        "group": user_decision(None, "已确认候选字段不代表独立受试者分组。"),
        "positive_class": user_decision("阳性", "用户确认阳性为二分类正类。"),
    }
    decisions.update(extra_decisions or {})
    return PlanPreviewV2Request(
        dataset_id=summary.dataset_id,
        review=build_ai_review(summary),
        control=ExperimentControl(mode=mode),
        field_decisions=decisions,
    )
