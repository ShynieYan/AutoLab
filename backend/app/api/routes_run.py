from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

from app.automl.config_schema import ExperimentRunResult
from app.evaluation.artifact_service import get_model_artifact
from app.evaluation.store import default_evaluation_artifact_store
from app.planner.schemas import CompileFeedback, ExperimentPlan
from app.results.aggregation import build_experiment_summary
from app.results.context_store import default_results_context_store
from app.results.schemas import EvaluationArtifactResponse, ExperimentSummaryResponse
from app.run.schemas import RunRecord, RunStatus
from app.run.service import start_run
from app.run.store import default_run_store
from app.schemas.p0 import DatasetSummary
from app.setup.confirmation import PlanConfirmationError, confirmed_plan_store
from app.setup.dataset_context import DatasetContextNotFoundError, load_dataset_summary

router = APIRouter()


class RunStartRequest(BaseModel):
    confirmed_plan_id: Optional[str] = None
    experiment_plan: Optional[ExperimentPlan] = None
    dataset_summary: Optional[DatasetSummary] = None

    @model_validator(mode="after")
    def require_start_source(self):
        if not self.confirmed_plan_id and self.experiment_plan is None:
            raise ValueError("confirmed_plan_id or experiment_plan is required.")
        return self


class RunResultSummary(BaseModel):
    status: str
    best_model: Optional[str] = None
    ranking_count: int = 0
    failed_model_count: int = 0


class RunStartResponse(BaseModel):
    run_id: str
    experiment_id: str
    status: RunStatus
    logs: list[str] = Field(default_factory=list)
    result_summary: RunResultSummary
    compile_feedback: Optional[CompileFeedback] = None
    plan_id: Optional[str] = None
    plan_revision: Optional[int] = None
    control_mode: Optional[str] = None
    confirmed_at: Optional[str] = None


class RunRecordResponse(BaseModel):
    run_id: str
    experiment_id: str
    status: RunStatus
    logs: list[str] = Field(default_factory=list)
    error: Optional[str] = None
    compile_feedback: Optional[CompileFeedback] = None
    plan_id: Optional[str] = None
    plan_revision: Optional[int] = None
    control_mode: Optional[str] = None
    confirmed_at: Optional[str] = None


@router.post("/start", response_model=RunStartResponse)
def start_run_api(request: RunStartRequest) -> RunStartResponse:
    plan = request.experiment_plan
    summary = request.dataset_summary
    persisted = None
    confirmed_snapshot = None
    if request.confirmed_plan_id:
        try:
            persisted = confirmed_plan_store.get_latest_record(request.confirmed_plan_id)
            if persisted.status != "confirmed":
                raise PlanConfirmationError(
                    "PLAN_NOT_CONFIRMED",
                    "只有已确认的最新实验方案可以启动。",
                    409,
                )
            confirmed = persisted.to_confirmed_plan()
            if confirmed is None:
                raise PlanConfirmationError("PLAN_CONFIRMATION_MISSING", "实验方案缺少确认信息。", 409)
            plan = confirmed.experiment_plan
            confirmed_snapshot = confirmed
            if plan.dataset_id != confirmed.dataset_id or plan.dataset_id != persisted.preview.dataset_id:
                raise PlanConfirmationError("PLAN_DATASET_MISMATCH", "实验方案与确认记录的数据集不一致。", 409)
            summary = load_dataset_summary(confirmed.dataset_id)
            if summary.dataset_id != confirmed.dataset_id:
                raise PlanConfirmationError("DATASET_MISMATCH", "当前数据集与已确认方案不一致。", 409)
            persisted = confirmed_plan_store.transition_status(
                persisted.plan_id, persisted.revision, "confirmed", "running"
            )
        except DatasetContextNotFoundError as exc:
            raise HTTPException(
                status_code=404,
                detail={"code": "DATASET_NOT_FOUND", "message": str(exc)},
            ) from exc
        except PlanConfirmationError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail={"code": exc.code, "message": str(exc)},
            ) from exc

    if plan is None:
        raise HTTPException(status_code=422, detail="Experiment plan is required.")
    before_run_ids = set(default_run_store._records.keys())
    try:
        result = start_run(
            plan,
            store=default_run_store,
            plan_id=persisted.plan_id if persisted else None,
            plan_revision=persisted.revision if persisted else None,
            control_mode=persisted.experiment_control.mode if persisted else None,
            execution_mode="single_run",
            confirmed_at=persisted.confirmed_at if persisted else None,
            confirmed_plan_snapshot=confirmed_snapshot,
            reproduction_of_run_id=confirmed_snapshot.reproduction_of_run_id if confirmed_snapshot else None,
        )
    except Exception:
        if persisted:
            confirmed_plan_store.update_status(persisted.plan_id, persisted.revision, "failed")
        raise
    record = _get_created_record(before_run_ids)
    if persisted:
        confirmed_plan_store.update_status(
            persisted.plan_id,
            persisted.revision,
            "completed" if result.status == "completed" else "failed",
        )
    default_results_context_store.set(record.run_id, plan, summary)
    return RunStartResponse(
        run_id=record.run_id,
        experiment_id=record.experiment_id,
        status=record.status,
        logs=record.logs,
        result_summary=_to_result_summary(result),
        compile_feedback=record.compile_feedback,
        plan_id=record.plan_id,
        plan_revision=record.plan_revision,
        control_mode=record.control_mode,
        confirmed_at=record.confirmed_at.isoformat() if record.confirmed_at else None,
    )


@router.get("/{run_id}", response_model=RunRecordResponse)
def get_run_api(run_id: str) -> RunRecordResponse:
    record = _get_record_or_404(run_id)
    return RunRecordResponse(
        run_id=record.run_id,
        experiment_id=record.experiment_id,
        status=record.status,
        logs=record.logs,
        error=record.error,
        compile_feedback=record.compile_feedback,
        plan_id=record.plan_id,
        plan_revision=record.plan_revision,
        control_mode=record.control_mode,
        confirmed_at=record.confirmed_at.isoformat() if record.confirmed_at else None,
    )


@router.get("/{run_id}/result", response_model=ExperimentRunResult)
def get_run_result_api(run_id: str) -> ExperimentRunResult:
    record = _get_record_or_404(run_id)
    if record.result is None:
        raise HTTPException(status_code=409, detail="Experiment result is not available yet.")
    return record.result

@router.get("/{run_id}/summary", response_model=ExperimentSummaryResponse)
def get_run_summary_api(run_id: str) -> ExperimentSummaryResponse:
    record = _get_record_or_404(run_id)
    if record.result is None:
        raise HTTPException(status_code=409, detail="Experiment result is not available yet.")
    context = default_results_context_store.get(run_id)
    if context is None:
        plan = record.experiment_plan_snapshot
        if plan is None and record.confirmed_plan_snapshot is not None:
            plan = record.confirmed_plan_snapshot.experiment_plan
        if plan is None:
            raise HTTPException(status_code=409, detail="Results analysis context is not available for this run.")
        try:
            dataset_summary = load_dataset_summary(plan.dataset_id)
        except DatasetContextNotFoundError:
            dataset_summary = None
        default_results_context_store.set(run_id, plan, dataset_summary)
        context = default_results_context_store.get(run_id)
        if context is None:
            raise HTTPException(status_code=409, detail="Results analysis context could not be restored.")
    return build_experiment_summary(record, context)


@router.get("/{run_id}/evaluation/{model_id}", response_model=EvaluationArtifactResponse)
def get_run_evaluation_api(run_id: str, model_id: str) -> EvaluationArtifactResponse:
    record = default_run_store.get_run(run_id)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "run_not_found", "message": f"Run record does not exist: {run_id}"},
        )
    if record.result is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "result_not_available", "message": "Experiment result is not available yet."},
        )
    successful_models = {item.model_id for item in record.result.ranking}
    successful_models.update(
        model_key for model_key in record.result.metrics if not model_key.startswith("_")
    )
    if model_id not in successful_models:
        raise HTTPException(
            status_code=404,
            detail={"code": "model_not_found_for_run", "message": f"Model does not belong to run: {model_id}"},
        )
    artifact = get_model_artifact(run_id, model_id, default_evaluation_artifact_store)
    if artifact is None:
        return EvaluationArtifactResponse(
            available=False,
            run_id=run_id,
            model_id=model_id,
            reason="artifact_not_available",
        )
    return EvaluationArtifactResponse(
        available=True,
        run_id=run_id,
        model_id=model_id,
        artifact=artifact,
    )


def _get_created_record(before_run_ids: set[str]) -> RunRecord:
    created_run_ids = set(default_run_store._records.keys()) - before_run_ids
    if not created_run_ids:
        raise HTTPException(status_code=500, detail="Run Service did not create a run record.")

    run_id = max(
        created_run_ids,
        key=lambda item: default_run_store._records[item].created_at,
    )
    return default_run_store._records[run_id]


def _get_record_or_404(run_id: str) -> RunRecord:
    record = default_run_store.get_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Run record does not exist: {run_id}")
    return record


def _to_result_summary(result: ExperimentRunResult) -> RunResultSummary:
    return RunResultSummary(
        status=result.status,
        best_model=result.best_model,
        ranking_count=len(result.ranking),
        failed_model_count=len(result.failed_models),
    )
