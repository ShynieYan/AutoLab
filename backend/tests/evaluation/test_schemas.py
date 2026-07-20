import math

import pytest
from pydantic import ValidationError

from app.evaluation.schemas import EvaluationArtifact, PredictionCoverage
from app.evaluation.service import build_evaluation_artifact
from tests.evaluation.factories import binary_oof


def test_evaluation_artifact_json_round_trip() -> None:
    artifact = build_evaluation_artifact("logistic_regression", 1, "binary_classification", "stratified_k_fold", "f1", binary_oof(), "predict_proba")
    payload = artifact.model_dump(mode="json")
    assert EvaluationArtifact.model_validate(payload) == artifact
    assert artifact.detail_level == "full"


def test_schema_rejects_nan_and_infinity() -> None:
    for value in (math.nan, math.inf):
        with pytest.raises(ValidationError):
            EvaluationArtifact(model_id="ridge", task_type="regression", validation_strategy="k_fold", primary_metric="rmse", prediction_coverage=PredictionCoverage(original_count=1, predicted_count=1, missing_count=0, duplicate_count=0, complete_oof=True), scalar_metrics={"rmse": value})
