from app.automl.config_schema import ExperimentRunResult
from app.planner.schemas import ExperimentPlan
from app.schemas.p0 import DatasetSummary, ExperimentDraft


def test_p0_dataset_summary_does_not_require_p1_fields() -> None:
    summary = DatasetSummary(
        dataset_id="dataset-p0",
        filename="data.csv",
        format="csv",
        rows=2,
        columns=2,
        preview=[],
        column_summaries=[],
        target_candidates=["label"],
        group_candidates=[],
    )
    assert "missing_rate" not in summary.model_dump()
    assert "target_profile" not in summary.model_dump()


def test_p0_experiment_draft_does_not_require_control_mode() -> None:
    draft = ExperimentDraft(
        experiment_name="p0-experiment",
        dataset_id="dataset-p0",
        target_column="label",
    )
    assert "control_mode" not in draft.model_dump()
    assert draft.selection_mode == "agent_auto"


def test_p0_experiment_plan_does_not_require_p1_metadata() -> None:
    required_fields = ExperimentPlan.model_json_schema()["required"]
    assert "planner" not in required_fields
    assert "control" not in required_fields


def test_p0_run_result_does_not_require_analysis_or_optimization() -> None:
    result = ExperimentRunResult(
        status="completed",
        experiment_id="p0-experiment",
        best_model=None,
    )
    payload = result.model_dump()
    assert "analysis" not in payload
    assert "optimization" not in payload
    assert "rounds" not in payload

