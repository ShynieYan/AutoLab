from app.setup.rule_review import build_ai_review
from tests.setup.factories import make_classification_summary


def test_review_contains_chinese_algorithm_analysis_and_structured_facts() -> None:
    review = build_ai_review(make_classification_summary())

    assert review.source == "rule_based"
    assert review.dataset_facts.task_type == "binary_classification"
    assert review.dataset_facts.task_type_label == "二分类"
    assert review.dataset_facts.sample_count == 10
    assert review.dataset_facts.feature_count == 2
    assert review.dataset_facts.missing_rate > 0
    assert {item.label: item.count for item in review.dataset_facts.target_distribution} == {"阳性": 9, "阴性": 1}

    risks = {risk.risk_code: risk for risk in review.risks}
    assert risks["CLASS_IMBALANCE"].title == "类别分布不均衡"
    assert "少数类别" in risks["CLASS_IMBALANCE"].impact
    assert risks["POSSIBLE_GROUP_LEAKAGE"].title == "可能存在数据泄漏风险"
    assert all(risk.description and risk.impact and risk.suggestion for risk in review.risks)
    assert {model.value for model in review.configuration_options.models} == {
        "logistic_regression", "decision_tree_classifier", "random_forest", "svm",
        "knn_classifier", "gaussian_nb", "gradient_boosting_classifier", "xgboost_classifier",
    }
    assert all(option.description for option in review.configuration_options.metrics)


def test_review_questions_require_semantic_confirmation() -> None:
    review = build_ai_review(make_classification_summary())
    questions = {question.question_code: question for question in review.questions}

    assert questions["CONFIRM_TARGET"].question == "请确认本次实验需要预测的目标列。"
    assert questions["CONFIRM_GROUP"].options[-1].label == "不使用分组字段"
    assert "CONFIRM_POSITIVE_CLASS" in questions


def test_balanced_data_does_not_report_class_imbalance() -> None:
    review = build_ai_review(make_classification_summary(imbalanced=False))
    assert "CLASS_IMBALANCE" not in {risk.risk_code for risk in review.risks}
