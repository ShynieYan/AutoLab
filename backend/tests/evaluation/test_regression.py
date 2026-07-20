import math

from app.evaluation.regression import calculate_regression_evaluation


def test_regression_metrics_and_residual_direction() -> None:
    evaluation = calculate_regression_evaluation([1.0, 2.0, 3.0], [1.5, 1.5, 3.0])
    assert math.isclose(evaluation.mae, 1 / 3)
    assert math.isclose(evaluation.mse, 1 / 6)
    assert math.isclose(evaluation.rmse, math.sqrt(1 / 6))
    assert evaluation.points[0].residual == -0.5
    assert evaluation.points[1].residual == 0.5


def test_large_regression_points_are_sampled_after_metrics() -> None:
    values = list(range(2000))
    evaluation = calculate_regression_evaluation(values, values, random_seed=7)
    assert evaluation.mae == 0
    assert len(evaluation.points) == 1500
    assert evaluation.sample_metadata.original_count == 2000
    assert evaluation.sample_metadata.sampled
    assert [point.sample_position for point in evaluation.points] == [point.sample_position for point in calculate_regression_evaluation(values, values, random_seed=7).points]
