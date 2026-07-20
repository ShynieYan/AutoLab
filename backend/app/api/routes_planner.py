from typing import Any

from fastapi import APIRouter, HTTPException

from app.planner.rule_based_planner import generate_plan
from app.planner.schemas import ExperimentPlan, PlannerInput
from app.setup.dataset_context import DatasetContextNotFoundError, load_dataset_summary
from app.setup.confirmation import PlanConfirmationError, confirmed_plan_store
from app.setup.plan_preview import SetupV2ValidationError, build_plan_preview_v2, resolve_preview_constraints
from app.setup.schemas import PlanPreviewV2, PlanPreviewV2Request

router = APIRouter()


@router.post("/preview")
def create_plan_preview(payload: dict[str, Any]) -> ExperimentPlan:
    if "dataset_summary" in payload and "draft" in payload:
        return generate_plan(PlannerInput.model_validate(payload))

    raise HTTPException(status_code=400, detail="Planner preview requires dataset_summary and draft.")


@router.post("/rule-based", response_model=ExperimentPlan)
def create_rule_based_plan(planner_input: PlannerInput) -> ExperimentPlan:
    return generate_plan(planner_input)


@router.post("/preview-v2", response_model=PlanPreviewV2)
def create_plan_preview_v2(request: PlanPreviewV2Request) -> PlanPreviewV2:
    try:
        summary = load_dataset_summary(request.dataset_id)
        preview = build_plan_preview_v2(summary, request)
        constraints = resolve_preview_constraints(summary, request)
        return confirmed_plan_store.register_preview(preview, request, constraints)
    except DatasetContextNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SetupV2ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "setup_v2_validation_failed", "message": str(exc), "fields": exc.fields},
        ) from exc
    except PlanConfirmationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
