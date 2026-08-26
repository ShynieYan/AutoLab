from app.automl.config_schema import ExperimentRunResult, FailedModelItem, ModelRankingItem
from app.evaluation.comparison import build_model_comparison, fold_stability


def test_model_comparison_copies_existing_rank_and_adds_failed_model_without_reranking():
    result = ExperimentRunResult(
        status="completed", experiment_id="exp", best_model="ridge",
        ranking=[
            ModelRankingItem(rank=1, model_id="ridge", score=0.2, metric="rmse", fit_time_sec=0.5),
            ModelRankingItem(rank=2, model_id="linear_regression", score=0.3, metric="rmse", fit_time_sec=0.1),
        ],
        metrics={
            "ridge": {"best_fold_scores": [0.18, 0.22], "flash_kb": 12},
            "linear_regression": {"best_fold_scores": [0.28, 0.32], "flash_kb": 4},
        },
        failed_models=[FailedModelItem(model_id="svr", error="injected failure")],
    )
    summary = build_model_comparison(result, "regression", "minimize", {}, "rmse")
    assert [row.model_id for row in summary.rows] == ["ridge", "linear_regression", "svr"]
    assert [row.rank for row in summary.rows] == [1, 2, None]
    assert summary.best_model_id == "ridge" and summary.metric_direction == "minimize"
    assert summary.rows[0].model_size_kb == 12
    assert summary.rows[0].fold_stability.scores == [0.18, 0.22]
    assert summary.rows[-1].status == "failed" and summary.rows[-1].error == "injected failure"


def test_fold_stability_never_invents_missing_scores():
    missing = fold_stability("macro_f1", None)
    assert missing.status == "unavailable" and missing.scores == []
    single = fold_stability("macro_f1", [0.8])
    assert single.status == "unavailable" and single.mean == 0.8
