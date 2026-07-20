from app.automl.config_schema import ExperimentRunResult, ModelRankingItem
from app.planner.rule_based_planner import generate_plan
from app.planner.schemas import CompileFeedback, ValidationAdjustment
from app.schemas.p0 import ColumnSummary, DatasetSummary, ExperimentDraft
from app.schemas.p1 import ClassDistributionItem, DatasetSummaryV1, TargetProfile
from app.analyst.schemas import AnalystInput


def make_plan(task: str = "classification", metric: str = "macro_f1", group: bool = False):
    target_dtype = "float" if task == "regression" else "string"
    p0_summary = DatasetSummary(
        dataset_id="dataset-1",
        filename="data.csv",
        format="csv",
        rows=500,
        columns=3,
        preview=[],
        column_summaries=[
            ColumnSummary(name="feature", dtype="float", missing_ratio=0, unique_count=500),
            ColumnSummary(name="target", dtype=target_dtype, missing_ratio=0, unique_count=500 if task == "regression" else 2),
            ColumnSummary(name="patient_id", dtype="string", missing_ratio=0, unique_count=100),
        ],
        target_candidates=["target"],
        group_candidates=["patient_id"] if group else [],
    )
    return generate_plan(
        type("Input", (), {
            "dataset_summary": p0_summary,
            "draft": ExperimentDraft(
                experiment_name="experiment-1",
                dataset_id="dataset-1",
                target_column="target",
                group_column="patient_id" if group else None,
                metric=metric,
            ),
        })()
    )


def make_dataset(rows: int = 500, minority_ratio: float = 0.4, group: bool = False, missing_rate: float = 0.0):
    return DatasetSummaryV1(
        dataset_id="dataset-1",
        filename="data.csv",
        format="csv",
        rows=rows,
        columns=3,
        feature_count=1,
        missing_rate=missing_rate,
        target_profile=TargetProfile(
            column="target",
            dtype="string",
            unique_count=2,
            class_distribution=[
                ClassDistributionItem(label="majority", count=90, ratio=1 - minority_ratio),
                ClassDistributionItem(label="minority", count=10, ratio=minority_ratio),
            ],
        ),
        group_columns=["patient_id"] if group else [],
    )


def make_result(metric: str = "macro_f1", scores=(0.9, 0.8), folds=(0.89, 0.9, 0.91)):
    model_ids = ["random_forest", "logistic_regression"]
    ranking = [
        ModelRankingItem(rank=index, model_id=model_ids[index - 1], score=score, metric=metric, best_params={}, fit_time_sec=0.1)
        for index, score in enumerate(scores, start=1)
    ]
    metrics = {model_ids[0]: {"best_fold_scores": list(folds)}} if scores else {}
    return ExperimentRunResult(
        status="completed" if scores else "failed",
        experiment_id="experiment-1",
        best_model=model_ids[0] if scores else None,
        ranking=ranking,
        metrics=metrics,
    )


def make_input(**overrides):
    values = {
        "run_id": "run-1",
        "result": make_result(),
        "dataset_summary": make_dataset(),
        "experiment_plan": make_plan(),
    }
    values.update(overrides)
    return AnalystInput(**values)


def downgraded_group_feedback() -> CompileFeedback:
    return CompileFeedback(
        validation_adjustments=[
            ValidationAdjustment(
                field="validation.strategy",
                original_value="group_k_fold",
                compiled_value="stratified_k_fold",
                reason_code="engine_mvp_limitation",
                reason="Group validation is not supported by the current engine.",
            )
        ]
    )

