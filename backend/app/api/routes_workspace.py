from fastapi import APIRouter, HTTPException

from app.workspace.schemas import (
    WorkspaceCleanupExecuteRequest, WorkspaceCleanupPlan, WorkspaceCleanupRequest,
    WorkspaceCleanupResult, WorkspaceInventory,
)
from app.workspace.service import default_workspace_service


router = APIRouter()


@router.get("/inventory", response_model=WorkspaceInventory)
def inventory():
    return default_workspace_service.inventory()


@router.post("/cleanup/preview", response_model=WorkspaceCleanupPlan)
def cleanup_preview(request: WorkspaceCleanupRequest):
    return default_workspace_service.preview(request)


@router.post("/cleanup/execute", response_model=WorkspaceCleanupResult)
def cleanup_execute(request: WorkspaceCleanupExecuteRequest):
    try:
        return default_workspace_service.execute(request.cleanup_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

