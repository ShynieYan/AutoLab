from datetime import datetime, timezone

import yaml

from app.schemas.p0 import ColumnSummary
from app.schemas.p1 import (
    AnalysisReport,
    AnalysisWarning,
    ClassDistributionItem,
    DatasetSummaryV1,
    ExperimentRound,
    OptimizationAction,
    OptimizationSuggestion,
    PlannerMetadata,
    RecommendationReason,
    RoundStage,
    TargetProfile,
)


def _round_trip_json(model):
    payload = model.model_dump(mode="json")
    return type(model).model_validate(payload)


def _round_trip_yaml(model):
    payload = model.model_dump(mode="json")
    serialized = yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)
    return type(model).model_validate(yaml.safe_load(serialized))


def _analysis_report() -> AnalysisReport:
    return AnalysisReport(
        experiment_id="experiment-1",
        run_id="run-1",
        round_id=1,
        best_model="random_forest",
        primary_metric="macro_f1",
        metric_direction="maximize",
        score=0.9665,
        recommendation="save_model",
        reasons=[RecommendationReason(code="highest_score", message="Highest Macro F1.")],
        warnings=[AnalysisWarning(code="small_dataset", severity="warning", message="Dataset is small.")],
        summary="Random Forest achieved the best stable result.",
    )


def test_dataset_summary_v1_json_and_yaml_round_trip() -> None:
    summary = DatasetSummaryV1(
        dataset_id="dataset-1",
        filename="example.csv",
        format="csv",
        rows=100,
        columns=3,
        feature_count=2,
        missing_rate=0.01,
        target_profile=TargetProfile(
            column="label",
            dtype="string",
            unique_count=2,
            class_distribution=[
                ClassDistributionItem(label="negative", count=60, ratio=0.6),
                ClassDistributionItem(label="positive", count=40, ratio=0.4),
            ],
            imbalance_ratio=1.5,
        ),
        group_columns=["patient_id"],
        column_summaries=[
            ColumnSummary(name="label", dtype="string", missing_ratio=0, unique_count=2),
        ],
    )

    assert _round_trip_json(summary) == summary
    assert _round_trip_yaml(summary) == summary


def test_planner_metadata_datetime_is_json_safe() -> None:
    metadata = PlannerMetadata(
        mode="hybrid",
        source="rule_based",
        generated_at=datetime(2026, 7, 13, tzinfo=timezone.utc),
    )

    payload = metadata.model_dump(mode="json")
    assert payload["generated_at"] == "2026-07-13T00:00:00Z"
    assert _round_trip_yaml(metadata) == metadata


def test_analysis_optimization_and_round_yaml_round_trip() -> None:
    analysis = _analysis_report()
    suggestion = OptimizationSuggestion(
        experiment_id="experiment-1",
        source_round_id=1,
        should_continue=True,
        actions=[
            OptimizationAction(
                action="expand_search_space",
                reason_code="performance_below_threshold",
                priority="high",
                parameters={"budget": "standard"},
            )
        ],
        summary="Expand the search space before another run.",
    )
    experiment_round = ExperimentRound(
        round_id=1,
        trigger="initial",
        status="completed",
        stages=[RoundStage(name="analyzer", status="completed")],
        analysis=analysis,
        optimization=suggestion,
    )

    assert _round_trip_json(analysis) == analysis
    assert _round_trip_yaml(suggestion) == suggestion
    assert _round_trip_yaml(experiment_round) == experiment_round

