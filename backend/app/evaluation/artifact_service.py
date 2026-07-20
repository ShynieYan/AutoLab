from copy import deepcopy
from typing import Optional

from pydantic import BaseModel

from app.evaluation.schemas import EvaluationArtifact, PredictionCoverage
from app.evaluation.store import (
    ArtifactStoreStatus,
    InMemoryEvaluationArtifactStore,
    default_evaluation_artifact_store,
)


class EvaluationSummary(BaseModel):
    available: bool
    model_id: str
    task_type: str
    scalar_metrics: dict[str, Optional[float]]
    prediction_coverage: PredictionCoverage
    warning_codes: list[str]
    full_details_available: bool
    confusion_matrix: Optional[list[list[int]]] = None


def get_artifact_status(
    run_id: str,
    store: InMemoryEvaluationArtifactStore = default_evaluation_artifact_store,
) -> ArtifactStoreStatus:
    return store.get_status(run_id)


def get_model_artifact(
    run_id: str,
    model_id: str,
    store: InMemoryEvaluationArtifactStore = default_evaluation_artifact_store,
) -> Optional[EvaluationArtifact]:
    return store.get_model_artifact(run_id, model_id)


def list_model_artifacts(
    run_id: str,
    store: InMemoryEvaluationArtifactStore = default_evaluation_artifact_store,
) -> dict[str, EvaluationArtifact]:
    return store.get_run_artifacts(run_id)


def to_evaluation_summary(artifact: EvaluationArtifact) -> EvaluationSummary:
    confusion_matrix = None
    if artifact.classification is not None:
        confusion_matrix = artifact.classification.confusion_matrix.matrix
    return EvaluationSummary(
        available=True,
        model_id=artifact.model_id,
        task_type=artifact.task_type,
        scalar_metrics=dict(artifact.scalar_metrics),
        prediction_coverage=artifact.prediction_coverage.model_copy(deep=True),
        warning_codes=[warning.code for warning in artifact.warnings],
        full_details_available=artifact.detail_level == "full",
        confusion_matrix=deepcopy(confusion_matrix) if confusion_matrix is not None else None,
    )
