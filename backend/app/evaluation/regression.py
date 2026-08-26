import math
from typing import Any, Sequence

import numpy as np

from app.evaluation.sampling import deterministic_sample_positions
from app.evaluation.schemas import PlotSampleMetadata, RegressionEvaluation, RegressionPoint, ResidualSummaryArtifact


def calculate_regression_evaluation(y_true: Sequence[Any], y_pred: Sequence[Any], point_limit: int = 1500, random_seed: int = 42) -> RegressionEvaluation:
    true_values, pred_values = np.asarray(y_true, dtype=float), np.asarray(y_pred, dtype=float)
    if true_values.ndim != 1 or pred_values.ndim != 1 or len(true_values) != len(pred_values) or not len(true_values):
        raise ValueError("regression evaluation requires equal, non-empty one-dimensional inputs")
    if not np.all(np.isfinite(true_values)) or not np.all(np.isfinite(pred_values)):
        raise ValueError("regression inputs must contain only finite values")
    errors = true_values - pred_values
    mae = float(np.mean(np.abs(errors))); mse = float(np.mean(errors ** 2))
    total_variance = float(np.sum((true_values - np.mean(true_values)) ** 2))
    r2 = 1.0 - float(np.sum(errors ** 2)) / total_variance if len(true_values) >= 2 and total_variance else None
    positions = deterministic_sample_positions(len(true_values), point_limit, random_seed)
    points = [RegressionPoint(sample_position=i, true_value=float(true_values[i]), predicted_value=float(pred_values[i]), residual=float(errors[i])) for i in positions]
    sampled = len(true_values) > point_limit
    return RegressionEvaluation(mae=mae, mse=mse, rmse=math.sqrt(mse), r2=r2, points=points, sample_metadata=PlotSampleMetadata(sampled=sampled, original_count=len(true_values), display_count=len(points), sampling_method="uniform_without_replacement" if sampled else None, random_seed=random_seed if sampled else None))


def calculate_residual_summary(y_true: Sequence[Any], y_pred: Sequence[Any]) -> ResidualSummaryArtifact:
    errors = np.asarray(y_true, dtype=float) - np.asarray(y_pred, dtype=float)
    return ResidualSummaryArtifact(
        mean=float(np.mean(errors)), std=float(np.std(errors)), median=float(np.median(errors)),
        p05=float(np.quantile(errors, 0.05)), p25=float(np.quantile(errors, 0.25)),
        p75=float(np.quantile(errors, 0.75)), p95=float(np.quantile(errors, 0.95)),
        minimum=float(np.min(errors)), maximum=float(np.max(errors)),
    )
