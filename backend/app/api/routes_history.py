from fastapi import APIRouter, HTTPException, Query
from typing import Optional

from app.evaluation.store import default_evaluation_artifact_store
from app.history.schemas import ExperimentComparisonResponse, ExperimentHistoryDetail, ExperimentHistoryResponse, ReproducibilityManifest, HistoricalDraftResponse
from app.history.service import ExperimentHistoryService
from app.run.store import default_run_store
from app.optimization.schemas import OptimizationInsight
from app.optimization.service import OptimizationAdvisorService


router = APIRouter()


def _service() -> ExperimentHistoryService:
    return ExperimentHistoryService(default_run_store, default_evaluation_artifact_store)


def _advisor() -> OptimizationAdvisorService:
    return OptimizationAdvisorService(default_run_store, default_evaluation_artifact_store)


def _insight_count(run_id: str) -> int:
    try:
        return len(_advisor().get_insights(run_id) or [])
    except Exception:
        return 0


@router.get("", response_model=ExperimentHistoryResponse)
def list_experiments(
    query: Optional[str] = None, status: Optional[str] = None,
    task_type: Optional[str] = None, sort: str = "created_desc",
    page: int = 1, page_size: int = 20,
) -> ExperimentHistoryResponse:
    page = max(1, page)
    page_size = min(100, max(1, page_size))
    response = _service().list_history(query=query, status=status, task_type=task_type, sort=sort, page=page, page_size=page_size)
    return response.model_copy(update={"items": [
        item.model_copy(update={"optimization_insight_count": _insight_count(item.run_id)})
        for item in response.items
    ]})


@router.get("/{run_id}/reproducibility-manifest", response_model=ReproducibilityManifest)
def get_reproducibility_manifest(run_id: str) -> ReproducibilityManifest:
    response = _service().build_manifest(run_id)
    if response is None:
        raise HTTPException(status_code=404, detail="实验记录不存在。")
    return response


@router.post("/{run_id}/create-draft", response_model=HistoricalDraftResponse)
def create_draft_from_history(run_id: str) -> HistoricalDraftResponse:
    try:
        response = _service().create_draft_from_history(run_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=409, detail="历史数据集不可用，无法创建可编辑草案。") from exc
    if response is None:
        raise HTTPException(status_code=404, detail="实验记录不存在。")
    return response


@router.get("/compare", response_model=ExperimentComparisonResponse)
def compare_experiments(run_a: str = Query(...), run_b: str = Query(...)) -> ExperimentComparisonResponse:
    if run_a == run_b:
        raise HTTPException(status_code=422, detail="请选择两个不同的实验进行对比。")
    try:
        response = _service().compare(run_a, run_b)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail="只有已完成的实验可以进行对比。") from exc
    if response is None:
        raise HTTPException(status_code=404, detail="指定的实验记录不存在。")
    return response


@router.get("/{run_id}", response_model=ExperimentHistoryDetail)
def get_experiment_detail(run_id: str) -> ExperimentHistoryDetail:
    response = _service().get_detail(run_id)
    if response is None:
        raise HTTPException(status_code=404, detail="实验记录不存在。")
    return response


@router.get("/{run_id}/optimization-insights", response_model=list[OptimizationInsight])
def get_optimization_insights(run_id: str) -> list[OptimizationInsight]:
    insights = _advisor().get_insights(run_id)
    if insights is None:
        raise HTTPException(status_code=404, detail="实验记录不存在。")
    return insights
