from fastapi import APIRouter, HTTPException

from app.setup.confirmation import PlanConfirmationError, confirmed_plan_store
from app.setup.schemas import ConfirmedPlan, PlanConfirmRequest, PlanStateResponse


router = APIRouter()


@router.post("/{plan_id}/confirm", response_model=ConfirmedPlan)
def confirm_plan(plan_id: str, request: PlanConfirmRequest) -> ConfirmedPlan:
    try:
        return confirmed_plan_store.confirm(plan_id, request)
    except PlanConfirmationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc


@router.get("/{plan_id}", response_model=PlanStateResponse)
def get_plan_state(plan_id: str) -> PlanStateResponse:
    try:
        return confirmed_plan_store.get_latest(plan_id)
    except PlanConfirmationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
