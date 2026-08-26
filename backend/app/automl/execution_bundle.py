from typing import Optional, Union

from pydantic import BaseModel, Field

from app.automl.config_schema import ExperimentRunResult
from app.evaluation.schemas import EvaluationArtifact, ModelComparisonSummary


class ArtifactGenerationFailure(BaseModel):
    model_id: str
    trial_id: Optional[Union[int, str]] = None
    code: str = "EVALUATION_ARTIFACT_GENERATION_FAILED"
    message: str


class ExperimentExecutionBundle(BaseModel):
    result: ExperimentRunResult
    artifacts: dict[str, EvaluationArtifact] = Field(default_factory=dict)
    comparison_summary: Optional[ModelComparisonSummary] = None
    artifact_failures: list[ArtifactGenerationFailure] = Field(default_factory=list)
