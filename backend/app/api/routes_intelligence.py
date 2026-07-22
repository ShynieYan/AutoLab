from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.delivery.schemas import ExperimentIntelligenceReport
from app.evaluation.store import default_evaluation_artifact_store
from app.intelligence.service import ExperimentIntelligenceService
from app.run.store import default_run_store


router = APIRouter()


def _service():
    return ExperimentIntelligenceService(default_run_store, default_evaluation_artifact_store)


@router.post("/runs/{run_id}/intelligence", response_model=ExperimentIntelligenceReport)
def generate_intelligence(run_id: str, baseline_run_id: Optional[str] = Query(default=None)):
    try:
        return _service().generate(run_id, baseline_run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Experiment does not exist.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/runs/{run_id}/intelligence", response_model=ExperimentIntelligenceReport)
def get_intelligence(run_id: str):
    value = _service().get(run_id)
    if value is None:
        raise HTTPException(status_code=404, detail="Intelligence report is not available.")
    return value
