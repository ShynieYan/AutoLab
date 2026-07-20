import copy

from app.analyst.rule_based_analyzer import RuleBasedAnalyzer
from app.analyst.schemas import AnalystInput
from app.automl.config_schema import ExperimentRunResult
from tests.analyst.factories import (
    downgraded_group_feedback,
    make_dataset,
    make_input,
    make_plan,
    make_result,
)


def _codes(items):
    return {item.code for item in items}


def test_selects_best_model_for_maximize_metric_and_reports_lead() -> None:
    report = RuleBasedAnalyzer().analyze(make_input())
    assert report.best_model == "random_forest"
    assert report.score == 0.9
    assert {"BEST_SCORE", "MODEL_LEAD", "STABLE_CV"} <= _codes(report.reasons)
    assert report.recommendation == "save_model"


def test_minimize_metric_is_sorted_in_the_correct_direction() -> None:
    result = make_result(metric="rmse", scores=(0.8, 0.6), folds=(0.58, 0.6, 0.62))
    result.best_model = "logistic_regression"
    report = RuleBasedAnalyzer().analyze(
        make_input(result=result, experiment_plan=make_plan(task="regression", metric="rmse"))
    )
    assert report.metric_direction == "minimize"
    assert report.best_model == "logistic_regression"
    assert report.score == 0.6
    assert "MODEL_LEAD" in _codes(report.reasons)


def test_single_successful_model_is_supported() -> None:
    report = RuleBasedAnalyzer().analyze(make_input(result=make_result(scores=(0.9,))))
    assert "SINGLE_SUCCESSFUL_MODEL" in _codes(report.reasons)


def test_unstable_cv_requires_risk_review() -> None:
    report = RuleBasedAnalyzer().analyze(make_input(result=make_result(folds=(0.5, 0.9, 0.6))))
    assert "UNSTABLE_VALIDATION" in _codes(report.warnings)
    assert report.recommendation == "review_risk"


def test_missing_historical_fold_scores_are_handled() -> None:
    result = make_result()
    result.metrics = {}
    report = RuleBasedAnalyzer().analyze(make_input(result=result))
    assert "CV_STABILITY_UNAVAILABLE" in _codes(report.warnings)
    assert report.recommendation == "accept_with_warning"


def test_small_dataset_and_imbalance_produce_warnings() -> None:
    report = RuleBasedAnalyzer().analyze(make_input(dataset_summary=make_dataset(rows=100, minority_ratio=0.05)))
    assert {"SMALL_DATASET", "CLASS_IMBALANCE"} <= _codes(report.warnings)
    assert report.recommendation == "accept_with_warning"


def test_regression_does_not_report_class_imbalance() -> None:
    report = RuleBasedAnalyzer().analyze(
        make_input(
            dataset_summary=make_dataset(minority_ratio=0.01),
            experiment_plan=make_plan(task="regression", metric="rmse"),
            result=make_result(metric="rmse", scores=(0.5, 0.6)),
        )
    )
    assert "CLASS_IMBALANCE" not in _codes(report.warnings)


def test_unconfirmed_group_candidate_does_not_create_leakage_warning() -> None:
    report = RuleBasedAnalyzer().analyze(make_input(dataset_summary=make_dataset(group=True)))
    assert "POSSIBLE_DATA_LEAKAGE" not in _codes(report.warnings)


def test_compile_feedback_detects_downgraded_group_validation() -> None:
    report = RuleBasedAnalyzer().analyze(
        make_input(
            dataset_summary=make_dataset(group=True),
            experiment_plan=make_plan(group=True),
            compile_feedback=downgraded_group_feedback(),
        )
    )
    assert "POSSIBLE_DATA_LEAKAGE" in _codes(report.warnings)


def test_group_plan_executed_as_group_validation_has_no_false_leakage_warning() -> None:
    report = RuleBasedAnalyzer().analyze(
        make_input(dataset_summary=make_dataset(group=True), experiment_plan=make_plan(group=True))
    )
    assert "POSSIBLE_DATA_LEAKAGE" not in _codes(report.warnings)


def test_no_valid_model_returns_no_valid_model_report() -> None:
    result = ExperimentRunResult(status="failed", experiment_id="experiment-1")
    report = RuleBasedAnalyzer().analyze(make_input(result=result))
    assert report.recommendation == "no_valid_model"
    assert report.best_model is None
    assert "NO_VALID_MODEL" in _codes(report.warnings)


def test_declared_best_model_mismatch_is_reported() -> None:
    result = make_result()
    result.best_model = "logistic_regression"
    report = RuleBasedAnalyzer().analyze(make_input(result=result))
    assert "RESULT_BEST_MODEL_MISMATCH" in _codes(report.warnings)


def test_analyzer_does_not_mutate_input() -> None:
    analyst_input = make_input()
    before = copy.deepcopy(analyst_input.model_dump(mode="json"))
    RuleBasedAnalyzer().analyze(analyst_input)
    assert analyst_input.model_dump(mode="json") == before


def test_analysis_report_is_json_round_trip_safe() -> None:
    report = RuleBasedAnalyzer().analyze(make_input())
    assert type(report).model_validate(report.model_dump(mode="json")) == report


def test_satisfied_flash_constraint_is_reported_as_reason() -> None:
    result = make_result()
    result.metrics["_deployment_constraints"] = {
        "flash_limit_enabled": True,
        "flash_limit_kb": 512,
        "flash_evaluations": {"random_forest": {"actual_flash_kb": 128, "satisfied": True}},
    }
    report = RuleBasedAnalyzer().analyze(make_input(result=result))
    assert "FLASH_CONSTRAINT_SATISFIED" in _codes(report.reasons)


def test_exceeded_flash_constraint_reports_filtered_models() -> None:
    result = make_result()
    result.metrics["_deployment_constraints"] = {
        "flash_limit_enabled": True,
        "flash_limit_kb": 64,
        "flash_evaluations": {"random_forest": {"actual_flash_kb": 128, "satisfied": False}},
    }
    report = RuleBasedAnalyzer().analyze(make_input(result=result))
    assert "FLASH_LIMIT_FILTERED_MODELS" in _codes(report.warnings)
    assert report.recommendation == "accept_with_warning"
