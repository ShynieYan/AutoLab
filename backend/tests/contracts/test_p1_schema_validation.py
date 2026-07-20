import pytest
from pydantic import ValidationError

from app.schemas.p1 import (
    AnalysisReport,
    ClassDistributionItem,
    DatasetSummaryV1,
    ExperimentControl,
    ExperimentRound,
    FieldConstraint,
    OptimizationSuggestion,
)


@pytest.mark.parametrize("mode", ["ai_auto", "hybrid", "expert"])
def test_experiment_control_accepts_supported_modes(mode: str) -> None:
    control = ExperimentControl(
        mode=mode,
        metric_constraint=FieldConstraint(source="user", locked=mode != "ai_auto"),
    )
    assert control.mode == mode


def test_experiment_control_rejects_unknown_mode() -> None:
    with pytest.raises(ValidationError):
        ExperimentControl(mode="manual")


@pytest.mark.parametrize("ratio", [-0.01, 1.01])
def test_distribution_ratio_must_be_between_zero_and_one(ratio: float) -> None:
    with pytest.raises(ValidationError):
        ClassDistributionItem(label="positive", count=1, ratio=ratio)


def test_dataset_counts_and_missing_rate_are_bounded() -> None:
    with pytest.raises(ValidationError):
        DatasetSummaryV1(
            dataset_id="dataset-1",
            filename="data.csv",
            format="csv",
            rows=-1,
            columns=1,
            missing_rate=1.1,
        )


def test_round_id_must_start_at_one() -> None:
    with pytest.raises(ValidationError):
        ExperimentRound(round_id=0, trigger="initial", status="queued")


def test_valid_recommendation_requires_model_and_score() -> None:
    with pytest.raises(ValidationError):
        AnalysisReport(
            experiment_id="experiment-1",
            run_id="run-1",
            round_id=1,
            primary_metric="macro_f1",
            metric_direction="maximize",
            recommendation="save_model",
            summary="No result.",
        )


def test_no_valid_model_accepts_empty_model_and_score() -> None:
    report = AnalysisReport(
        experiment_id="experiment-1",
        run_id="run-1",
        round_id=1,
        primary_metric="macro_f1",
        metric_direction="maximize",
        recommendation="no_valid_model",
        summary="No model completed successfully.",
    )
    assert report.best_model is None
    assert report.score is None


def test_accept_with_warning_is_a_valid_recommendation() -> None:
    report = AnalysisReport(
        experiment_id="experiment-1",
        run_id="run-1",
        round_id=1,
        best_model="random_forest",
        primary_metric="macro_f1",
        metric_direction="maximize",
        score=0.9,
        recommendation="accept_with_warning",
        summary="The result is usable with a documented warning.",
    )
    assert report.recommendation == "accept_with_warning"


def test_continuation_requires_an_action() -> None:
    with pytest.raises(ValidationError):
        OptimizationSuggestion(
            experiment_id="experiment-1",
            source_round_id=1,
            should_continue=True,
            summary="Continue without a defined action.",
        )


def test_contracts_reject_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        ExperimentControl(mode="hybrid", unexpected=True)
