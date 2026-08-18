from fastapi import APIRouter, HTTPException, Query
from typing import Optional

from app.evaluation.store import default_evaluation_artifact_store
from app.history.schemas import ExperimentComparisonResponse, ExperimentDesignSnapshot, ExperimentHistoryDetail, ExperimentHistoryResponse, ReproducibilityManifest, HistoricalDraftResponse, ReproductionComparisonResponse, ReproductionPreflightResponse
from app.delivery.lineage import LineageService
from app.delivery.schemas import LineageGraph
from app.history.service import ExperimentHistoryService
from app.run.store import default_run_store
from app.optimization.schemas import OptimizationInsight
from app.optimization.service import OptimizationAdvisorService
from app.delivery.export_service import default_model_export_service


router = APIRouter()


@router.get("/navigation-summary")
def navigation_summary():
    runs = default_run_store.list_runs()
    exports = default_model_export_service.list_all()
    statuses = {"running": 0, "completed": 0, "failed": 0, "agent": 0}
    for run in runs:
        value = run.status.value.lower() if hasattr(run.status, "value") else str(run.status).lower()
        if value in {"queued", "running"}:
            statuses["running"] += 1
        elif value in statuses:
            statuses[value] += 1
        if run.control_mode == "ai_auto":
            statuses["agent"] += 1
    return {
        "total": len(runs), **statuses,
        "model_packages": len(exports),
        "reproductions": sum(1 for run in runs if run.reproduction_of_run_id),
        "deployment_validations": sum(1 for item in exports if item.deployment_validation_path),
    }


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


@router.get("/{run_id}/design-snapshot", response_model=ExperimentDesignSnapshot)
def get_experiment_design_snapshot(run_id: str) -> ExperimentDesignSnapshot:
    response = _service().build_design_snapshot(run_id)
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


@router.post("/{run_id}/reproduction-preflight", response_model=ReproductionPreflightResponse)
def reproduction_preflight(run_id: str):
    response = _service().reproduction_preflight(run_id)
    if response is None:
        raise HTTPException(status_code=404, detail="实验记录不存在。")
    return response


@router.get("/{run_id}/lineage", response_model=LineageGraph)
def get_lineage(run_id: str):
    response = LineageService(default_run_store).graph(run_id)
    if response is None:
        raise HTTPException(status_code=404, detail="实验记录不存在。")
    return response


@router.get("/{run_id}/reproduction-comparison", response_model=ReproductionComparisonResponse)
def reproduction_comparison(run_id: str, candidate_run_id: str = Query(...)):
    try:
        response = _service().reproduction_comparison(run_id, candidate_run_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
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
