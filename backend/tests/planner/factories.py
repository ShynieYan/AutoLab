from app.planner.schemas import (
    ExperimentPlan,
    PlanMetric,
    PlanModel,
    PlanModels,
    PlanTask,
    PlanValidation,
)
from app.schemas.p0 import ColumnSummary, DatasetSummary, ExperimentDraft


def make_draft(**updates) -> ExperimentDraft:
    values = {
        "experiment_name": "controlled-experiment",
        "dataset_id": "dataset-1",
        "target_column": "target",
    }
    values.update(updates)
    return ExperimentDraft(**values)


def make_plan(**updates) -> ExperimentPlan:
    values = {
        "experiment_name": "controlled-experiment",
        "dataset_id": "dataset-1",
        "filename": "data.csv",
        "rows": 20,
        "columns": 3,
        "trial_budget": "standard",
        "target_column": "target",
        "feature_columns": ["feature"],
        "task": PlanTask(task_type="classification", subtype="binary"),
        "metric": PlanMetric(primary="f1"),
        "validation": PlanValidation(strategy="stratified_k_fold", folds=5),
        "models": PlanModels(
            included=[
                PlanModel(id="logistic_regression", display_name="Logistic Regression"),
                PlanModel(id="random_forest", display_name="Random Forest"),
            ]
        ),
        "yaml_preview": "schema_version: '0.1'\n",
    }
    values.update(updates)
    return ExperimentPlan(**values)


def make_dataset() -> DatasetSummary:
    return DatasetSummary(
        dataset_id="dataset-1",
        filename="data.csv",
        format="csv",
        rows=20,
        columns=3,
        preview=[],
        column_summaries=[
            ColumnSummary(name="feature", dtype="float", missing_ratio=0, unique_count=20),
            ColumnSummary(name="target", dtype="bool", missing_ratio=0, unique_count=2),
        ],
        target_candidates=["target"],
        group_candidates=[],
    )
